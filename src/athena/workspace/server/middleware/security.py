"""Zero Trust ingress validation and Token Bucket rate limiting middleware (ENG-32).

Implements:
1. Dual-zone ingress trust model (LOCAL_HOST vs REMOTE_TUNNEL).
2. Timing-safe ingress secret verification via hmac.compare_digest.
3. Zero-trust Cloudflare Access identity validation (Cf-Access-Authenticated-User-Email).
4. In-memory Token Bucket rate limiter with bounded keys (2000), idle TTL, and LRU eviction.
5. Resource-protection tier classification (Tier 0 to Tier 5).
6. Scoped research execution concurrency guard for POST /research/submit and /campaigns/{id}/start.
7. Structured security audit logging with zero secret leakage.
"""

import hmac
import math
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from athena.core.logging import get_logger
from athena.models.research_job import ResearchJobStatus
from athena.workspace.server.config import (
    EndpointTier,
    IngressZone,
    TierConfig,
    classify_endpoint,
    get_rate_limit_max_keys,
    get_rate_limit_ttl_seconds,
    get_tier_config,
    get_tunnel_secret,
    is_loopback_address,
    is_rate_limit_enabled,
    is_valid_email,
)

logger = get_logger("athena.security")

CAMPAIGN_START_PATTERN = re.compile(r"^/api/v1/campaigns/[^/]+/start$")


@dataclass
class BucketState:
    """In-memory state for a token bucket."""

    tokens: float
    last_updated: float
    last_accessed: float


class TokenBucketLimiter:
    """Thread-safe bounded in-memory token bucket rate limiter with LRU/TTL eviction."""

    def __init__(self, max_keys: int = 2000, ttl_seconds: float = 300.0) -> None:
        self.max_keys = max_keys
        self.ttl_seconds = ttl_seconds
        self._buckets: OrderedDict[str, BucketState] = OrderedDict()
        self._lock = threading.Lock()

    def check_and_consume(
        self,
        key: str,
        tier: EndpointTier,
        tier_config: TierConfig,
    ) -> tuple[bool, int, float, float]:
        """Check rate limit for a key and consume 1 token if available.

        Returns:
            (allowed, remaining_tokens, reset_after_seconds, retry_after_seconds)
        """
        now = time.monotonic()
        with self._lock:
            # Check and evict expired/stale keys if capacity exceeded
            if len(self._buckets) >= self.max_keys and key not in self._buckets:
                self._evict_stale_or_lru(now)

            if key in self._buckets:
                state = self._buckets[key]
                self._buckets.move_to_end(key)
            else:
                state = BucketState(
                    tokens=float(tier_config.burst),
                    last_updated=now,
                    last_accessed=now,
                )
                self._buckets[key] = state

            # Replenish tokens based on elapsed monotonic time
            elapsed = max(0.0, now - state.last_updated)
            replenish_rate = tier_config.rate / 60.0  # tokens per second
            new_tokens = min(float(tier_config.burst), state.tokens + elapsed * replenish_rate)

            state.last_updated = now
            state.last_accessed = now

            if new_tokens >= 1.0:
                state.tokens = new_tokens - 1.0
                remaining = int(state.tokens)
                reset_after = (tier_config.burst - state.tokens) / replenish_rate if replenish_rate > 0 else 0.0
                return True, remaining, reset_after, 0.0
            else:
                state.tokens = new_tokens
                remaining = 0
                reset_after = (tier_config.burst - state.tokens) / replenish_rate if replenish_rate > 0 else 0.0
                retry_after = (1.0 - state.tokens) / replenish_rate if replenish_rate > 0 else 1.0
                return False, remaining, reset_after, retry_after

    def _evict_stale_or_lru(self, now: float) -> None:
        """Evict expired keys first; if still above cap, evict oldest LRU entries."""
        stale_keys = [k for k, v in self._buckets.items() if (now - v.last_accessed) > self.ttl_seconds]
        for k in stale_keys:
            del self._buckets[k]

        # If still at capacity, evict oldest 10%
        if len(self._buckets) >= self.max_keys:
            evict_count = max(1, self.max_keys // 10)
            for _ in range(evict_count):
                if self._buckets:
                    self._buckets.popitem(last=False)

    def clear(self) -> None:
        """Clear all active buckets."""
        with self._lock:
            self._buckets.clear()


_GLOBAL_LIMITER: TokenBucketLimiter | None = None


def get_limiter() -> TokenBucketLimiter:
    """Retrieve global TokenBucketLimiter singleton."""
    global _GLOBAL_LIMITER
    if _GLOBAL_LIMITER is None:
        _GLOBAL_LIMITER = TokenBucketLimiter(
            max_keys=get_rate_limit_max_keys(),
            ttl_seconds=get_rate_limit_ttl_seconds(),
        )
    return _GLOBAL_LIMITER


def reset_limiter() -> None:
    """Reset global rate limiter instance (used for testing)."""
    global _GLOBAL_LIMITER
    if _GLOBAL_LIMITER is not None:
        _GLOBAL_LIMITER.clear()
    _GLOBAL_LIMITER = None


def has_active_research_execution() -> bool:
    """Check if any research job is currently in active execution lifecycle."""
    try:
        from athena.research.execution import research_execution_engine

        engines = [research_execution_engine]
        try:
            from athena.workspace.server.dependencies import get_workspace_context

            ctx = get_workspace_context()
            if hasattr(ctx, "research_engine") and ctx.research_engine not in engines:
                engines.append(ctx.research_engine)
        except Exception:
            pass

        active_statuses = {
            ResearchJobStatus.VALIDATING,
            ResearchJobStatus.GENERATING,
            ResearchJobStatus.RUNNING,
            ResearchJobStatus.ANALYZING,
        }

        for eng in engines:
            for job in eng.list_jobs():
                if job.status in active_statuses:
                    return True
    except Exception:
        pass
    return False


class AthenaSecurityMiddleware(BaseHTTPMiddleware):
    """FastAPI/Starlette security middleware for ingress verification and rate limiting."""

    def __init__(
        self,
        app: Any,
        limiter: TokenBucketLimiter | None = None,
        custom_tunnel_secret: str | None = None,
    ) -> None:
        super().__init__(app)
        self.limiter = limiter if limiter is not None else TokenBucketLimiter(
            max_keys=get_rate_limit_max_keys(),
            ttl_seconds=get_rate_limit_ttl_seconds(),
        )
        self.custom_tunnel_secret = custom_tunnel_secret

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Inspect ingress headers, enforce trust zones, check rate limits, and dispatch."""
        path = request.url.path
        method = request.method.upper()

        # 1. Loopback binding verification (network trust boundary)
        client_host = request.client.host if request.client else None
        if not is_loopback_address(client_host):
            logger.warning(
                "direct_non_loopback_access_rejected",
                client_ip=client_host,
                path=path,
            )
            return JSONResponse(
                status_code=403,
                content={"detail": "Forbidden: Direct non-loopback access not permitted."},
            )

        # 2. CORS preflight OPTIONS requests bypass rate limiting & ingress secret checks on loopback
        if method == "OPTIONS":
            return await call_next(request)

        # 3. Dual-zone ingress trust model & secret verification
        tunnel_secret_header = request.headers.get("X-Athena-Tunnel-Secret")
        configured_secret = (
            self.custom_tunnel_secret if self.custom_tunnel_secret is not None else get_tunnel_secret()
        )

        identity: str
        zone: IngressZone

        if tunnel_secret_header is not None:
            # Client asserts REMOTE_TUNNEL ingress zone
            if not configured_secret:
                logger.warning(
                    "invalid_tunnel_secret_rejected",
                    client_ip=client_host,
                    path=path,
                )
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Forbidden: Invalid ingress tunnel secret."},
                )

            # Timing-safe comparison using hmac.compare_digest
            secret_matches = hmac.compare_digest(
                tunnel_secret_header.encode("utf-8"),
                configured_secret.encode("utf-8"),
            )
            if not secret_matches:
                logger.warning(
                    "invalid_tunnel_secret_rejected",
                    client_ip=client_host,
                    path=path,
                )
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Forbidden: Invalid ingress tunnel secret."},
                )

            # Authenticated remote tunnel request: validate Cloudflare Access-provided user email
            cf_email = request.headers.get("Cf-Access-Authenticated-User-Email")
            if not cf_email or not cf_email.strip():
                logger.warning(
                    "missing_cloudflare_access_email",
                    client_ip=client_host,
                    path=path,
                )
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Unauthorized: Missing Cloudflare Access user email header."},
                )

            if not is_valid_email(cf_email):
                logger.warning(
                    "malformed_cloudflare_access_email",
                    client_ip=client_host,
                    path=path,
                )
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Unauthorized: Malformed Cloudflare Access user email format."},
                )

            zone = IngressZone.REMOTE_TUNNEL
            identity = cf_email.strip()
            logger.info(
                "remote_tunnel_request_authenticated",
                identity=identity,
                path=path,
                method=method,
            )
        else:
            # Client connects without tunnel secret -> LOCAL_HOST zone
            zone = IngressZone.LOCAL_HOST
            identity = "localhost"
            # Naked Cloudflare Access headers on LOCAL_HOST are ignored for identity

        # Store security attributes on request state
        request.state.ingress_zone = zone
        request.state.identity = identity

        # 4. Scoped Research Execution Concurrency Guard
        is_execution_submission = (
            method == "POST"
            and (path == "/api/v1/research/submit" or bool(CAMPAIGN_START_PATTERN.match(path)))
        )
        if is_execution_submission and has_active_research_execution():
            logger.warning(
                "research_concurrency_limit_exceeded",
                identity=identity,
                path=path,
                method=method,
            )
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "A research execution job is already running. Concurrent executions are restricted.",
                    "retry_after": 30,
                },
                headers={"Retry-After": "30"},
            )

        # 5. Rate Limiting via Token Bucket
        tier = classify_endpoint(method, path)
        rate_limit_enabled = is_rate_limit_enabled()
        tier_config = get_tier_config(tier)

        rate_limit_key = f"{zone.value}:{identity}:{tier.value}"
        allowed, remaining, reset_after, retry_after = True, tier_config.burst, 0.0, 0.0

        if rate_limit_enabled:
            allowed, remaining, reset_after, retry_after = self.limiter.check_and_consume(
                key=rate_limit_key,
                tier=tier,
                tier_config=tier_config,
            )

            if not allowed:
                logger.warning(
                    "rate_limit_exceeded",
                    identity=identity,
                    zone=zone.value,
                    tier=tier.value,
                    path=path,
                    retry_after=retry_after,
                )
                retry_int = max(1, math.ceil(retry_after))
                return JSONResponse(
                    status_code=429,
                    content={"detail": f"Rate limit exceeded for tier '{tier.value}'. Try again in {retry_int}s."},
                    headers={
                        "Retry-After": str(retry_int),
                        "X-RateLimit-Limit": str(tier_config.burst),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(math.ceil(reset_after)),
                    },
                )

        # 6. Dispatch to downstream handlers
        response = await call_next(request)

        # 7. Inject Security and Rate Limit headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"

        if rate_limit_enabled:
            response.headers["X-RateLimit-Limit"] = str(tier_config.burst)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(math.ceil(reset_after))

        return response
