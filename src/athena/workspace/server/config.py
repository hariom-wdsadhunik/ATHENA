"""Security and ingress configuration for ATHENA Interactive Research Workspace (ENG-32).

Defines ingress trust zones, endpoint resource protection tiers, rate limiter
specifications, allowed CORS origins, and helper utilities.
"""

import ipaddress
import os
import re
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class IngressZone(StrEnum):
    """Network ingress trust zone classification."""

    LOCAL_HOST = "LOCAL_HOST"
    REMOTE_TUNNEL = "REMOTE_TUNNEL"


class EndpointTier(StrEnum):
    """Resource protection tiers for rate limiting."""

    HEALTH = "HEALTH"  # Tier 0: /api/v1/health
    STATIC_ASSET = "STATIC_ASSET"  # Tier 1: Static assets, root, favicon
    STANDARD_READ = "STANDARD_READ"  # Tier 2: Standard read APIs
    EXPENSIVE_OPERATION = "EXPENSIVE_OPERATION"  # Tier 3: Compute-heavy sweeps, reports, intelligence
    EXECUTION = "EXECUTION"  # Tier 4: Real execution triggers
    ADMIN_MUTATION = "ADMIN_MUTATION"  # Tier 5: Administrative state mutations


@dataclass(frozen=True)
class TierConfig:
    """Rate limit configuration for a specific endpoint tier."""

    rate: float  # Requests per minute
    burst: int  # Instantaneous burst token capacity


DEFAULT_TIER_CONFIGS: Final[dict[EndpointTier, TierConfig]] = {
    EndpointTier.HEALTH: TierConfig(rate=120.0, burst=20),
    EndpointTier.STATIC_ASSET: TierConfig(rate=300.0, burst=50),
    EndpointTier.STANDARD_READ: TierConfig(rate=120.0, burst=30),
    EndpointTier.EXPENSIVE_OPERATION: TierConfig(rate=30.0, burst=5),
    EndpointTier.EXECUTION: TierConfig(rate=6.0, burst=2),
    EndpointTier.ADMIN_MUTATION: TierConfig(rate=20.0, burst=5),
}


def get_tier_config(tier: EndpointTier) -> TierConfig:
    """Retrieve rate limit config for an endpoint tier with environment override support.

    Operational defaults are provided by DEFAULT_TIER_CONFIGS and can be configured
    via environment variables:
        ATHENA_RATE_LIMIT_<TIER>_RATE (float, requests per minute)
        ATHENA_RATE_LIMIT_<TIER>_BURST (int, token burst capacity)
    """
    default = DEFAULT_TIER_CONFIGS[tier]
    env_rate_str = os.environ.get(f"ATHENA_RATE_LIMIT_{tier.value}_RATE", "")
    env_burst_str = os.environ.get(f"ATHENA_RATE_LIMIT_{tier.value}_BURST", "")
    rate = default.rate
    burst = default.burst
    if env_rate_str.strip():
        with suppress(ValueError):
            rate = float(env_rate_str.strip())
    if env_burst_str.strip():
        with suppress(ValueError):
            burst = int(env_burst_str.strip())
    return TierConfig(rate=rate, burst=burst)


DEFAULT_ALLOWED_ORIGINS: Final[list[str]] = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://athena.internal:8000",
    "https://athena.internal:8000",
]

# Email validation pattern for Cloudflare Access identity
EMAIL_REGEX: Final[re.Pattern[str]] = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


def get_tunnel_secret() -> str:
    """Retrieve configured ATHENA tunnel secret from environment."""
    return os.environ.get("ATHENA_TUNNEL_SECRET", "").strip()


def get_allowed_origins() -> list[str]:
    """Retrieve allowed CORS origins combining defaults and environment configuration."""
    env_origins = os.environ.get("ATHENA_ALLOWED_ORIGINS", "")
    if not env_origins.strip():
        return list(DEFAULT_ALLOWED_ORIGINS)

    custom = [origin.strip() for origin in env_origins.split(",") if origin.strip()]
    merged = list(DEFAULT_ALLOWED_ORIGINS)
    for c in custom:
        if c not in merged:
            merged.append(c)
    return merged


def is_rate_limit_enabled() -> bool:
    """Check whether rate limiting is active."""
    val = os.environ.get("ATHENA_RATE_LIMIT_ENABLED", "true").strip().lower()
    return val in ("true", "1", "yes", "on")


def get_rate_limit_max_keys() -> int:
    """Retrieve maximum capacity for in-memory token bucket tracking."""
    try:
        return int(os.environ.get("ATHENA_RATE_LIMIT_MAX_KEYS", "2000"))
    except ValueError:
        return 2000


def get_rate_limit_ttl_seconds() -> float:
    """Retrieve idle key TTL in seconds for rate limiter cache eviction."""
    try:
        return float(os.environ.get("ATHENA_RATE_LIMIT_TTL_SECONDS", "300.0"))
    except ValueError:
        return 300.0


def get_ws_max_per_client() -> int:
    """Retrieve maximum concurrent WebSocket connections per client."""
    try:
        return int(os.environ.get("ATHENA_WS_MAX_PER_CLIENT", "5"))
    except ValueError:
        return 5


def get_ws_max_total() -> int:
    """Retrieve maximum total concurrent WebSocket connections."""
    try:
        return int(os.environ.get("ATHENA_WS_MAX_TOTAL", "15"))
    except ValueError:
        return 15


def is_loopback_address(host: str | None) -> bool:
    """Determine if a client host address is a local loopback address."""
    if not host:
        return False
    clean_host = host.strip().lower()
    if clean_host in ("127.0.0.1", "::1", "localhost", "testclient"):
        return True
    try:
        ip = ipaddress.ip_address(clean_host)
        return ip.is_loopback
    except ValueError:
        return False


def is_valid_email(email: str | None) -> bool:
    """Validate format of Cloudflare Access authenticated email address."""
    if not email:
        return False
    clean = email.strip()
    if len(clean) > 254 or " " in clean:
        return False
    return bool(EMAIL_REGEX.match(clean))


def classify_endpoint(method: str, path: str) -> EndpointTier:
    """Classify an incoming HTTP request method and path into an EndpointTier."""
    norm_method = method.upper()
    norm_path = path.rstrip("/") if len(path) > 1 else path

    # Health check is Tier 0
    if norm_path == "/api/v1/health":
        return EndpointTier.HEALTH

    # Static assets, favicon, UI HTML root are Tier 1
    if norm_path in ("", "/", "/favicon.ico") or (not norm_path.startswith("/api/") and not norm_path.startswith("/ws")):
        return EndpointTier.STATIC_ASSET

    # Execution endpoints (Tier 4)
    if norm_method == "POST":
        if norm_path == "/api/v1/research/submit":
            return EndpointTier.EXECUTION
        if norm_path.startswith("/api/v1/campaigns/") and norm_path.endswith("/start"):
            return EndpointTier.EXECUTION

    # Expensive operations (Tier 3)
    if (
        norm_path == "/api/v1/research/validate"
        or norm_path == "/api/v1/experiments/compare"
        or norm_path in ("/api/v1/catalog/compare", "/api/v1/catalog/pareto")
        or norm_path.startswith("/api/v1/intelligence")
        or norm_path.endswith("/exploration")
        or norm_path.startswith("/api/v1/reports/sweeps")
        or (norm_method == "POST" and norm_path.startswith("/api/v1/scientist/"))
        or (norm_method == "POST" and norm_path.startswith("/api/v1/storage/verify"))
    ):
        return EndpointTier.EXPENSIVE_OPERATION

    # Admin mutations (Tier 5)
    if norm_method in ("POST", "PUT", "DELETE", "PATCH"):
        return EndpointTier.ADMIN_MUTATION

    # Standard read endpoints (Tier 2)
    return EndpointTier.STANDARD_READ
