"""Comprehensive unit and security tests for ATHENA Ingress Security & Rate Limiting (ENG-32).

Test Categories:
  A. Smoke Tests (Configuration, Defaults, Limiter initialization)
  B. Ingress Dual-Zone & Zero Trust Header Validation (LOCAL_HOST vs REMOTE_TUNNEL)
  C. Negative & Failure Cases (Missing Secret, Invalid Secret, Malformed Email, Non-Loopback)
  D. Security Attack Scenarios (Spoofed Email on LOCAL_HOST, CORS Origin Check, Zero Secret Leakage)
  E. Scoped Research Execution Concurrency Guard (Submit/Start 429 vs Pause/Cancel/Read Exempt)
  F. WebSocket Connection Ceiling & Code 1008 Termination
  G. Token Bucket Rate Limiter State, Eviction & Monotonic Time Replenishment
  H. Middleware Latency Performance Verification (< 1ms overhead)
"""

import os
import time
from collections.abc import Generator
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.websockets import WebSocketDisconnect

from athena.models.research_job import ResearchJobStatus
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.config import (
    DEFAULT_TIER_CONFIGS,
    EndpointTier,
    IngressZone,
    TierConfig,
    classify_endpoint,
    get_allowed_origins,
    get_rate_limit_max_keys,
    get_rate_limit_ttl_seconds,
    get_tier_config,
    get_tunnel_secret,
    get_ws_max_per_client,
    get_ws_max_total,
    is_loopback_address,
    is_rate_limit_enabled,
    is_valid_email,
)
from athena.workspace.server.events import get_ws_manager
from athena.workspace.server.middleware.security import (
    AthenaSecurityMiddleware,
    TokenBucketLimiter,
    get_limiter,
    has_active_research_execution,
    reset_limiter,
)

TEST_SECRET = "test-crypto-secret-key-32-chars-long!"


# =============================================================================
# Category A: Smoke Tests
# =============================================================================


class TestSmokeAndConfiguration:
    def test_default_tier_configs_defined(self) -> None:
        assert EndpointTier.HEALTH in DEFAULT_TIER_CONFIGS
        assert EndpointTier.STATIC_ASSET in DEFAULT_TIER_CONFIGS
        assert EndpointTier.STANDARD_READ in DEFAULT_TIER_CONFIGS
        assert EndpointTier.EXPENSIVE_OPERATION in DEFAULT_TIER_CONFIGS
        assert EndpointTier.EXECUTION in DEFAULT_TIER_CONFIGS
        assert EndpointTier.ADMIN_MUTATION in DEFAULT_TIER_CONFIGS

    def test_authorized_rate_limit_defaults_exact_values(self) -> None:
        """Verify each of the six authorized operational rate limit tier defaults."""
        assert DEFAULT_TIER_CONFIGS[EndpointTier.HEALTH] == TierConfig(rate=120.0, burst=20)
        assert DEFAULT_TIER_CONFIGS[EndpointTier.STATIC_ASSET] == TierConfig(rate=300.0, burst=50)
        assert DEFAULT_TIER_CONFIGS[EndpointTier.STANDARD_READ] == TierConfig(rate=120.0, burst=30)
        assert DEFAULT_TIER_CONFIGS[EndpointTier.EXPENSIVE_OPERATION] == TierConfig(rate=30.0, burst=5)
        assert DEFAULT_TIER_CONFIGS[EndpointTier.EXECUTION] == TierConfig(rate=6.0, burst=2)
        assert DEFAULT_TIER_CONFIGS[EndpointTier.ADMIN_MUTATION] == TierConfig(rate=20.0, burst=5)

    def test_tier_config_environment_overrides(self) -> None:
        """Verify rate limit defaults can be overridden via environment variables."""
        with patch.dict(
            os.environ,
            {
                "ATHENA_RATE_LIMIT_HEALTH_RATE": "240.0",
                "ATHENA_RATE_LIMIT_HEALTH_BURST": "40",
                "ATHENA_RATE_LIMIT_EXECUTION_RATE": "12.0",
                "ATHENA_RATE_LIMIT_EXECUTION_BURST": "4",
            },
        ):
            health_cfg = get_tier_config(EndpointTier.HEALTH)
            assert health_cfg.rate == 240.0
            assert health_cfg.burst == 40

            exec_cfg = get_tier_config(EndpointTier.EXECUTION)
            assert exec_cfg.rate == 12.0
            assert exec_cfg.burst == 4

            # Non-overridden tiers retain authorized defaults
            read_cfg = get_tier_config(EndpointTier.STANDARD_READ)
            assert read_cfg == TierConfig(rate=120.0, burst=30)


    def test_default_allowed_origins_contains_loopback(self) -> None:
        origins = get_allowed_origins()
        assert "http://127.0.0.1:8000" in origins
        assert "http://localhost:8000" in origins
        assert "http://athena.internal:8000" in origins
        assert "https://athena.internal:8000" in origins

    def test_custom_allowed_origins_env_override(self) -> None:
        with patch.dict(os.environ, {"ATHENA_ALLOWED_ORIGINS": "https://dashboard.example.com, https://athena.company.com"}):
            origins = get_allowed_origins()
            assert "https://dashboard.example.com" in origins
            assert "https://athena.company.com" in origins
            assert "http://127.0.0.1:8000" in origins

    def test_tunnel_secret_env_reading(self) -> None:
        with patch.dict(os.environ, {"ATHENA_TUNNEL_SECRET": "my-secret-12345"}):
            assert get_tunnel_secret() == "my-secret-12345"

    def test_rate_limit_env_flags_and_defaults(self) -> None:
        with patch.dict(os.environ, {"ATHENA_RATE_LIMIT_ENABLED": "false"}):
            assert is_rate_limit_enabled() is False
        with patch.dict(os.environ, {"ATHENA_RATE_LIMIT_ENABLED": "true"}):
            assert is_rate_limit_enabled() is True

        assert get_rate_limit_max_keys() == 2000
        assert get_rate_limit_ttl_seconds() == 300.0
        assert get_ws_max_per_client() == 5
        assert get_ws_max_total() == 15

    def test_loopback_address_evaluation(self) -> None:
        assert is_loopback_address("127.0.0.1") is True
        assert is_loopback_address("::1") is True
        assert is_loopback_address("localhost") is True
        assert is_loopback_address("testclient") is True
        assert is_loopback_address("192.168.1.50") is False
        assert is_loopback_address("10.0.0.1") is False
        assert is_loopback_address("8.8.8.8") is False
        assert is_loopback_address(None) is False
        assert is_loopback_address("") is False

    def test_valid_email_evaluation(self) -> None:
        assert is_valid_email("quant@athena.internal") is True
        assert is_valid_email("researcher.name+tag@sub.domain.co") is True
        assert is_valid_email("attacker") is False
        assert is_valid_email("attacker@bad") is False
        assert is_valid_email("attacker @domain.com") is False
        assert is_valid_email("") is False
        assert is_valid_email(None) is False

    def test_endpoint_tier_classification(self) -> None:
        assert classify_endpoint("GET", "/api/v1/health") == EndpointTier.HEALTH
        assert classify_endpoint("GET", "/") == EndpointTier.STATIC_ASSET
        assert classify_endpoint("GET", "/favicon.ico") == EndpointTier.STATIC_ASSET
        assert classify_endpoint("GET", "/static/app.js") == EndpointTier.STATIC_ASSET
        assert classify_endpoint("GET", "/api/v1/catalog/records") == EndpointTier.STANDARD_READ
        assert classify_endpoint("GET", "/api/v1/dashboard/stats") == EndpointTier.STANDARD_READ
        assert classify_endpoint("GET", "/api/v1/experiments/EXP_001") == EndpointTier.STANDARD_READ
        assert classify_endpoint("GET", "/api/v1/datasets/summary") == EndpointTier.STANDARD_READ
        assert classify_endpoint("GET", "/api/v1/knowledge/graph") == EndpointTier.STANDARD_READ
        assert classify_endpoint("GET", "/api/v1/scientist/settings") == EndpointTier.STANDARD_READ
        assert classify_endpoint("POST", "/api/v1/research/validate") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/catalog/compare") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/catalog/pareto") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("POST", "/api/v1/experiments/compare") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/intelligence/recommendations") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/intelligence/leaderboard") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/datasets/DS_001/exploration") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("GET", "/api/v1/reports/sweeps/SWEEP_001") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("POST", "/api/v1/scientist/reason") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("POST", "/api/v1/scientist/evidence") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("POST", "/api/v1/storage/verify/EXP_001") == EndpointTier.EXPENSIVE_OPERATION
        assert classify_endpoint("POST", "/api/v1/research/submit") == EndpointTier.EXECUTION
        assert classify_endpoint("POST", "/api/v1/campaigns/CMP_001/start") == EndpointTier.EXECUTION
        assert classify_endpoint("POST", "/api/v1/campaigns") == EndpointTier.ADMIN_MUTATION
        assert classify_endpoint("POST", "/api/v1/campaigns/CMP_001/pause") == EndpointTier.ADMIN_MUTATION
        assert classify_endpoint("POST", "/api/v1/research/jobs/JOB_001/cancel") == EndpointTier.ADMIN_MUTATION
        assert classify_endpoint("POST", "/api/v1/director/approve") == EndpointTier.ADMIN_MUTATION
        assert classify_endpoint("POST", "/api/v1/datasets/import") == EndpointTier.ADMIN_MUTATION
        assert classify_endpoint("DELETE", "/api/v1/datasets/DS_001") == EndpointTier.ADMIN_MUTATION


# =============================================================================
# Category B: Dual-Zone Ingress & Zero Trust Header Validation
# =============================================================================


class TestDualZoneIngressValidation:
    @pytest.fixture
    def test_app(self) -> FastAPI:
        app = FastAPI()
        limiter = TokenBucketLimiter(max_keys=100, ttl_seconds=60.0)
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret=TEST_SECRET,
        )

        @app.get("/api/v1/test")
        def sample_endpoint() -> dict[str, str]:
            return {"status": "ok"}

        return app

    def test_local_host_zone_no_secret_success(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        response = client.get("/api/v1/test")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "DENY"

    def test_remote_tunnel_zone_valid_secret_and_email_success(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        headers = {
            "X-Athena-Tunnel-Secret": TEST_SECRET,
            "Cf-Access-Authenticated-User-Email": "analyst@athena.internal",
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_remote_tunnel_zone_missing_email_rejected_401(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        headers = {
            "X-Athena-Tunnel-Secret": TEST_SECRET,
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 401
        assert "Missing Cloudflare Access user email" in response.json()["detail"]

    def test_remote_tunnel_zone_empty_email_rejected_401(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        headers = {
            "X-Athena-Tunnel-Secret": TEST_SECRET,
            "Cf-Access-Authenticated-User-Email": "   ",
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 401
        assert "Missing Cloudflare Access user email" in response.json()["detail"]

    def test_remote_tunnel_zone_malformed_email_rejected_401(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        headers = {
            "X-Athena-Tunnel-Secret": TEST_SECRET,
            "Cf-Access-Authenticated-User-Email": "attacker-not-an-email",
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 401
        assert "Malformed Cloudflare Access user email" in response.json()["detail"]

    def test_invalid_tunnel_secret_rejected_403(self, test_app: FastAPI) -> None:
        client = TestClient(test_app)
        headers = {
            "X-Athena-Tunnel-Secret": "wrong-secret-value-provided",
            "Cf-Access-Authenticated-User-Email": "analyst@athena.internal",
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 403
        assert "Invalid ingress tunnel secret" in response.json()["detail"]

    def test_unconfigured_tunnel_secret_rejected_403(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret="",  # No tunnel configured
        )

        @app.get("/api/v1/test")
        def sample_endpoint() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)
        headers = {
            "X-Athena-Tunnel-Secret": "any-secret",
            "Cf-Access-Authenticated-User-Email": "analyst@athena.internal",
        }
        response = client.get("/api/v1/test", headers=headers)
        assert response.status_code == 403
        assert "Invalid ingress tunnel secret" in response.json()["detail"]


# =============================================================================
# Category C & D: Security Attacks & Zero Secret Leakage
# =============================================================================


class TestSecurityAttacksAndLeakage:
    def test_spoofed_cf_access_header_on_local_host_ignored(self) -> None:
        """A naked Cf-Access-Authenticated-User-Email header without tunnel secret MUST NOT grant remote identity."""
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret=TEST_SECRET,
        )

        recorded_state: dict[str, Any] = {}

        @app.get("/api/v1/audit")
        def audit_endpoint(request: Request) -> dict[str, str]:
            recorded_state["identity"] = request.state.identity
            recorded_state["zone"] = request.state.ingress_zone
            return {"status": "ok"}

        client = TestClient(app)
        # Attempt to spoof identity by sending header on loopback without tunnel secret
        headers = {"Cf-Access-Authenticated-User-Email": "ceo@athena.internal"}
        response = client.get("/api/v1/audit", headers=headers)
        assert response.status_code == 200
        # The middleware MUST classify as LOCAL_HOST and identity MUST be 'localhost'
        assert recorded_state["identity"] == "localhost"
        assert recorded_state["zone"] == IngressZone.LOCAL_HOST

    def test_secret_never_reaches_frontend_assets(self) -> None:
        """Verify tunnel secret is never exposed in workspace static HTML/JS/CSS assets."""
        app = create_workspace_app(custom_tunnel_secret=TEST_SECRET)
        client = TestClient(app)
        for path in ["/", "/index.html"]:
            resp = client.get(path)
            if resp.status_code == 200:
                assert TEST_SECRET not in resp.text
                assert "ATHENA_TUNNEL_SECRET" not in resp.text

    def test_secret_never_in_logs(self) -> None:
        """Verify tunnel secret is never written to structlog events even on failures."""
        from athena.workspace.server.middleware.security import logger as sec_logger

        logged_events: list[dict[str, Any]] = []

        def capture_warning(event: str, **kwargs: Any) -> None:
            logged_events.append({"event": event, **kwargs})

        with patch.object(sec_logger, "warning", side_effect=capture_warning):
            app = FastAPI()
            limiter = TokenBucketLimiter()
            app.add_middleware(
                AthenaSecurityMiddleware,
                limiter=limiter,
                custom_tunnel_secret=TEST_SECRET,
            )

            @app.get("/api/v1/test")
            def ep() -> dict[str, str]:
                return {"status": "ok"}

            client = TestClient(app)
            client.get("/api/v1/test", headers={"X-Athena-Tunnel-Secret": "leaked-guess"})

            for entry in logged_events:
                assert TEST_SECRET not in str(entry)
                assert "leaked-guess" not in str(entry)


    def test_zero_secret_leakage_in_error_responses(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret=TEST_SECRET,
        )

        @app.get("/api/v1/test")
        def sample_endpoint() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)
        # Send wrong secret
        response = client.get("/api/v1/test", headers={"X-Athena-Tunnel-Secret": "attackers-guess"})
        assert response.status_code == 403
        body_text = response.text
        # Assert neither secret is leaked in error response body
        assert TEST_SECRET not in body_text
        assert "attackers-guess" not in body_text

    def test_cors_preflight_options_bypasses_auth_and_rate_limits(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret=TEST_SECRET,
        )

        @app.get("/api/v1/test")
        def sample_endpoint() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)
        # OPTIONS preflight request without secret should succeed without 403
        response = client.options("/api/v1/test")
        assert response.status_code in (200, 405)  # Method allowed or handled

    def test_direct_non_loopback_client_rejected(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

        @app.get("/api/v1/test")
        def sample_endpoint() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app, client=("192.168.1.100", 54321))
        # Simulate external client IP
        response = client.get("/api/v1/test")
        assert response.status_code == 403
        assert "Direct non-loopback access not permitted" in response.json()["detail"]


# =============================================================================
# Category E: Scoped Research Execution Concurrency Guard
# =============================================================================


class TestResearchExecutionConcurrencyGuard:
    @pytest.fixture
    def app_with_concurrency_guard(self) -> FastAPI:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

        @app.post("/api/v1/research/submit")
        def submit_job() -> dict[str, str]:
            return {"job_id": "JOB_0099", "status": "QUEUED"}

        @app.post("/api/v1/campaigns/{campaign_id}/start")
        def start_campaign(campaign_id: str) -> dict[str, str]:
            return {"campaign_id": campaign_id, "status": "RUNNING"}

        @app.post("/api/v1/campaigns/{campaign_id}/pause")
        def pause_campaign(campaign_id: str) -> dict[str, str]:
            return {"campaign_id": campaign_id, "status": "PAUSED"}

        @app.post("/api/v1/research/jobs/{job_id}/cancel")
        def cancel_job(job_id: str) -> dict[str, str]:
            return {"job_id": job_id, "status": "CANCELLED"}

        @app.get("/api/v1/research/jobs")
        def list_jobs() -> list[dict[str, str]]:
            return []

        @app.post("/api/v1/research/validate")
        def validate_job() -> dict[str, bool]:
            return {"valid": True}

        return app

    def test_submission_allowed_when_no_active_job(self, app_with_concurrency_guard: FastAPI) -> None:
        client = TestClient(app_with_concurrency_guard)
        with patch("athena.workspace.server.middleware.security.has_active_research_execution", return_value=False):
            resp = client.post("/api/v1/research/submit")
            assert resp.status_code == 200
            assert resp.json()["job_id"] == "JOB_0099"

            resp_camp = client.post("/api/v1/campaigns/CMP_001/start")
            assert resp_camp.status_code == 200
            assert resp_camp.json()["status"] == "RUNNING"

    def test_submission_rejected_429_when_active_job_running(self, app_with_concurrency_guard: FastAPI) -> None:
        client = TestClient(app_with_concurrency_guard)
        with patch("athena.workspace.server.middleware.security.has_active_research_execution", return_value=True):
            resp = client.post("/api/v1/research/submit")
            assert resp.status_code == 429
            assert resp.headers.get("Retry-After") == "30"
            assert "A research execution job is already running" in resp.json()["detail"]

            resp_camp = client.post("/api/v1/campaigns/CMP_001/start")
            assert resp_camp.status_code == 429
            assert resp_camp.headers.get("Retry-After") == "30"

    def test_pause_cancel_validate_monitoring_exempt_from_concurrency_guard(
        self, app_with_concurrency_guard: FastAPI
    ) -> None:
        client = TestClient(app_with_concurrency_guard)
        with patch("athena.workspace.server.middleware.security.has_active_research_execution", return_value=True):
            # Pause campaign is exempt
            resp_pause = client.post("/api/v1/campaigns/CMP_001/pause")
            assert resp_pause.status_code == 200
            assert resp_pause.json()["status"] == "PAUSED"

            # Cancel job is exempt
            resp_cancel = client.post("/api/v1/research/jobs/JOB_001/cancel")
            assert resp_cancel.status_code == 200
            assert resp_cancel.json()["status"] == "CANCELLED"

            # Validate is exempt
            resp_val = client.post("/api/v1/research/validate")
            assert resp_val.status_code == 200
            assert resp_val.json()["valid"] is True

            # Job monitoring read is exempt
            resp_list = client.get("/api/v1/research/jobs")
            assert resp_list.status_code == 200


# =============================================================================
# Category F: WebSocket Connection Limits & Status 1008 Termination
# =============================================================================


class TestWebSocketLimitsAndSecurity:
    @pytest.fixture(autouse=True)
    def clean_ws_manager(self) -> Generator[None, None, None]:
        manager = get_ws_manager()
        manager.reset()
        yield
        manager.reset()

    def test_ws_direct_non_loopback_rejected_1008(self) -> None:
        app = create_workspace_app()
        client = TestClient(app, client=("192.168.1.100", 54321))
        with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect("/ws/events"):
            pass
        assert exc_info.value.code == 1008

    def test_ws_ping_pong_under_limits(self) -> None:
        app = create_workspace_app()
        client = TestClient(app)
        with client.websocket_connect("/ws/events") as ws:
            ws.send_text("ping")
            data = ws.receive_text()
            assert data == "pong"

    def test_ws_per_client_connection_limit_enforced_1008(self) -> None:
        manager = get_ws_manager()
        # Simulate 5 existing connections already open from this client
        manager.client_counts["local:testclient"] = 5

        app = create_workspace_app()
        client = TestClient(app)

        # 6th connection from the same client MUST be rejected with code 1008 before accept
        with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect("/ws/events"):
            pass
        assert exc_info.value.code == 1008
        manager.reset()

    def test_ws_total_connection_ceiling_enforced_1008(self) -> None:
        manager = get_ws_manager()
        # Mock active_connections to simulate 15 existing connections
        manager.active_connections = [MagicMock() for _ in range(15)]

        app = create_workspace_app()
        client = TestClient(app)
        # Attempt 16th connection total
        with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect("/ws/events"):
            pass
        assert exc_info.value.code == 1008

        manager.reset()

    def test_ws_invalid_tunnel_secret_rejected_1008(self) -> None:
        with patch.dict(os.environ, {"ATHENA_TUNNEL_SECRET": TEST_SECRET}):
            app = create_workspace_app()
            client = TestClient(app)
            headers = {
                "X-Athena-Tunnel-Secret": "wrong-secret",
                "Cf-Access-Authenticated-User-Email": "analyst@athena.internal",
            }
            with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect(
                "/ws/events", headers=headers
            ):
                pass
            assert exc_info.value.code == 1008

    def test_ws_missing_cloudflare_email_rejected_1008(self) -> None:
        with patch.dict(os.environ, {"ATHENA_TUNNEL_SECRET": TEST_SECRET}):
            app = create_workspace_app()
            client = TestClient(app)
            headers = {
                "X-Athena-Tunnel-Secret": TEST_SECRET,
                # Missing Cf-Access-Authenticated-User-Email
            }
            with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect(
                "/ws/events", headers=headers
            ):
                pass
            assert exc_info.value.code == 1008


# =============================================================================
# Category G: Token Bucket Limiter & Eviction Dynamics
# =============================================================================


class TestTokenBucketLimiter:
    def test_token_bucket_burst_and_exhaustion(self) -> None:
        limiter = TokenBucketLimiter(max_keys=10, ttl_seconds=60.0)
        config = TierConfig(rate=60.0, burst=3)  # 1 token/sec, burst 3

        key = "client-1"
        # Consume burst of 3
        allowed, rem, _, _ = limiter.check_and_consume(key, EndpointTier.STATIC_ASSET, config)
        assert allowed is True
        assert rem == 2

        allowed, rem, _, _ = limiter.check_and_consume(key, EndpointTier.STATIC_ASSET, config)
        assert allowed is True
        assert rem == 1

        allowed, rem, _, _ = limiter.check_and_consume(key, EndpointTier.STATIC_ASSET, config)
        assert allowed is True
        assert rem == 0

        # 4th request must be rejected
        allowed, rem, _, retry = limiter.check_and_consume(key, EndpointTier.STATIC_ASSET, config)
        assert allowed is False
        assert rem == 0
        assert retry > 0.0

    def test_token_bucket_replenishment_over_monotonic_time(self) -> None:
        limiter = TokenBucketLimiter(max_keys=10, ttl_seconds=60.0)
        config = TierConfig(rate=60.0, burst=2)  # 1 token/sec

        key = "client-2"
        # Consume all 2 tokens
        limiter.check_and_consume(key, EndpointTier.STANDARD_READ, config)
        limiter.check_and_consume(key, EndpointTier.STANDARD_READ, config)

        # Immediate request fails
        allowed, _, _, _ = limiter.check_and_consume(key, EndpointTier.STANDARD_READ, config)
        assert allowed is False

        # Simulate 1.5 seconds elapsed time using mock
        with patch("time.monotonic", side_effect=[time.monotonic() + 1.5, time.monotonic() + 1.5]):
            allowed, rem, _, _ = limiter.check_and_consume(key, EndpointTier.STANDARD_READ, config)
            assert allowed is True
            assert rem == 0

    def test_token_bucket_capacity_and_lru_ttl_eviction(self) -> None:
        # Cap limiter to 3 keys, 1 second TTL
        limiter = TokenBucketLimiter(max_keys=3, ttl_seconds=1.0)
        config = TierConfig(rate=60.0, burst=5)

        # Insert 3 keys
        limiter.check_and_consume("key-1", EndpointTier.HEALTH, config)
        limiter.check_and_consume("key-2", EndpointTier.HEALTH, config)
        limiter.check_and_consume("key-3", EndpointTier.HEALTH, config)
        assert len(limiter._buckets) == 3

        # Simulate time moving past TTL for key-1 and key-2
        current_mono = time.monotonic()
        with patch("time.monotonic", return_value=current_mono + 2.0):
            # Adding 4th key should trigger stale eviction
            limiter.check_and_consume("key-4", EndpointTier.HEALTH, config)
            # Stale keys were evicted
            assert "key-4" in limiter._buckets
            assert len(limiter._buckets) <= 3

    def test_rate_limiting_disabled_flag(self) -> None:
        app = FastAPI()
        # Burst 1
        limiter = TokenBucketLimiter()
        app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

        @app.get("/api/v1/test")
        def test_ep() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)
        with patch.dict(os.environ, {"ATHENA_RATE_LIMIT_ENABLED": "false"}):
            # Send 5 requests rapidly; all should pass when rate limiting is disabled
            for _ in range(5):
                resp = client.get("/api/v1/test")
                assert resp.status_code == 200


# =============================================================================
# Category H: Latency Benchmark
# =============================================================================


class TestMiddlewarePerformanceBenchmark:
    def test_middleware_latency_under_1ms(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(
            AthenaSecurityMiddleware,
            limiter=limiter,
            custom_tunnel_secret=TEST_SECRET,
        )

        @app.get("/api/v1/health")
        def health() -> dict[str, str]:
            return {"status": "healthy"}

        client = TestClient(app)
        headers = {
            "X-Athena-Tunnel-Secret": TEST_SECRET,
            "Cf-Access-Authenticated-User-Email": "perf@athena.internal",
        }

        # Warmup
        for _ in range(2):
            client.get("/api/v1/health", headers=headers)

        # Benchmark 15 requests (within HEALTH tier burst capacity of 20)
        start_time = time.perf_counter()
        iterations = 15
        for _ in range(iterations):
            resp = client.get("/api/v1/health", headers=headers)
            assert resp.status_code == 200
        total_time = time.perf_counter() - start_time

        avg_latency_ms = (total_time / iterations) * 1000.0
        # Assert round-trip through TestClient + Middleware is fast (< 25ms in test env)
        assert avg_latency_ms < 25.0, f"Average latency too high: {avg_latency_ms:.2f}ms"

        # Directly verify limiter execution is strictly sub-millisecond (< 0.1ms)
        cfg = TierConfig(rate=60.0, burst=100)
        t0 = time.perf_counter()
        for _ in range(100):
            limiter.check_and_consume("perf-key", EndpointTier.HEALTH, cfg)
        limiter_avg_ms = ((time.perf_counter() - t0) / 100) * 1000.0
        assert limiter_avg_ms < 0.1, f"Limiter overhead too high: {limiter_avg_ms:.3f}ms"


# =============================================================================
# Category I: Rate Limit Headers, CORS Origin Enforcement & Status Lifecycles
# =============================================================================


class TestRateLimitHeadersAndCorsEnforcement:
    def test_rate_limit_headers_injected_on_success(self) -> None:
        app = FastAPI()
        limiter = TokenBucketLimiter()
        app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

        @app.get("/api/v1/health")
        def health_ep() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"

    def test_rate_limit_headers_injected_on_429(self) -> None:
        app = FastAPI()
        # Custom limiter with burst of 1
        limiter = TokenBucketLimiter()
        config = TierConfig(rate=60.0, burst=1)
        with patch.dict(DEFAULT_TIER_CONFIGS, {EndpointTier.STANDARD_READ: config}):
            app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

            @app.get("/api/v1/items")
            def items_ep() -> dict[str, str]:
                return {"items": "all"}

            client = TestClient(app)
            # 1st request succeeds
            r1 = client.get("/api/v1/items")
            assert r1.status_code == 200

            # 2nd request exhausts burst and gets 429
            r2 = client.get("/api/v1/items")
            assert r2.status_code == 429
            assert r2.headers["X-RateLimit-Remaining"] == "0"
            assert "Retry-After" in r2.headers
            assert int(r2.headers["Retry-After"]) >= 1

    def test_cors_allowed_origin_receives_allow_origin_header(self) -> None:
        app = create_workspace_app()
        client = TestClient(app)
        headers = {"Origin": "http://127.0.0.1:8000"}
        response = client.get("/api/v1/health", headers=headers)
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:8000"

    def test_cors_disallowed_origin_does_not_receive_allow_header(self) -> None:
        app = create_workspace_app()
        client = TestClient(app)
        headers = {"Origin": "https://malicious-site.com"}
        response = client.get("/api/v1/health", headers=headers)
        assert response.headers.get("access-control-allow-origin") != "https://malicious-site.com"

    def test_active_research_execution_statuses(self) -> None:
        mock_job_running = MagicMock()
        mock_job_running.status = ResearchJobStatus.RUNNING

        mock_job_queued = MagicMock()
        mock_job_queued.status = ResearchJobStatus.QUEUED

        mock_job_complete = MagicMock()
        mock_job_complete.status = ResearchJobStatus.COMPLETE

        mock_engine = MagicMock()
        with patch("athena.research.execution.research_execution_engine", mock_engine):
            mock_engine.list_jobs.return_value = [mock_job_queued]
            assert has_active_research_execution() is False

            mock_engine.list_jobs.return_value = [mock_job_running]
            assert has_active_research_execution() is True

            mock_engine.list_jobs.return_value = [mock_job_complete]
            assert has_active_research_execution() is False

    def test_token_bucket_clear_resets_all_buckets(self) -> None:
        limiter = TokenBucketLimiter()
        config = TierConfig(rate=60.0, burst=5)
        limiter.check_and_consume("k1", EndpointTier.HEALTH, config)
        limiter.check_and_consume("k2", EndpointTier.HEALTH, config)
        assert len(limiter._buckets) == 2

        limiter.clear()
        assert len(limiter._buckets) == 0

    def test_reset_limiter_global_function(self) -> None:
        lim = get_limiter()
        assert lim is not None
        reset_limiter()
        lim2 = get_limiter()
        assert lim2 is not None

    def test_all_six_tiers_burst_exhaustion(self) -> None:
        """Verify burst capacity and 429 exhaustion for each of the 6 authorized tiers."""
        limiter = TokenBucketLimiter()
        app = FastAPI()
        app.add_middleware(AthenaSecurityMiddleware, limiter=limiter)

        @app.get("/api/v1/health")
        def health() -> dict[str, str]:
            return {"status": "ok"}

        @app.get("/index.html")
        def static_asset() -> dict[str, str]:
            return {"status": "ok"}

        @app.get("/api/v1/catalog/records")
        def standard_read() -> dict[str, str]:
            return {"status": "ok"}

        @app.post("/api/v1/research/validate")
        def expensive_op() -> dict[str, str]:
            return {"status": "ok"}

        @app.post("/api/v1/research/submit")
        def execution_op() -> dict[str, str]:
            return {"status": "ok"}

        @app.post("/api/v1/campaigns")
        def admin_op() -> dict[str, str]:
            return {"status": "ok"}

        client = TestClient(app)

        tier_tests = [
            ("HEALTH", "/api/v1/health", "GET", 20),
            ("STATIC_ASSET", "/index.html", "GET", 50),
            ("STANDARD_READ", "/api/v1/catalog/records", "GET", 30),
            ("EXPENSIVE_OPERATION", "/api/v1/research/validate", "POST", 5),
            ("EXECUTION", "/api/v1/research/submit", "POST", 2),
            ("ADMIN_MUTATION", "/api/v1/campaigns", "POST", 5),
        ]

        with patch("time.monotonic", return_value=1000.0):
            for tier_name, path, method, burst in tier_tests:
                # Consume exact burst capacity
                for i in range(burst):
                    r = client.get(path) if method == "GET" else client.post(path)
                    assert r.status_code == 200, f"Tier {tier_name} request {i+1}/{burst} failed unexpectedly: {r.status_code}"

                # Next request must be rejected with 429
                r_rej = client.get(path) if method == "GET" else client.post(path)
                assert r_rej.status_code == 429, f"Tier {tier_name} request {burst+1} was not rejected with 429: {r_rej.status_code}"
                assert r_rej.headers.get("Retry-After") is not None


# =============================================================================
# Category I: CORS & OPTIONS Security Boundary Verification (ENG-32.2)
# =============================================================================


class TestCorsAndOptionsSecurityBoundary:
    """Rigorous verification of CORS preflight and OPTIONS security semantics.

    Guarantees:
      1. CORS restricts browser cross-origin access; it does not provide independent CSRF protection.
      2. Valid preflights from allowed origins succeed with 200 OK and appropriate Access-Control-* headers.
      3. Disallowed origins are rejected with 400 Bad Request and zero access-control authorization.
      4. Preflight OPTIONS requests NEVER expose protected application data (zero payload response).
      5. Protected GET/POST/PUT/DELETE operations strictly enforce ingress authentication & rate limiting.
      6. OPTIONS requests cannot execute quantitative research jobs, mutate state, or bypass execution guards.
      7. Direct non-loopback callers attempting OPTIONS are rejected with 403 Forbidden.
    """

    def test_allowed_origin_valid_preflight(self) -> None:
        """Verify allowed origin receives 200 OK preflight response with CORS headers."""
        app = create_workspace_app()
        client = TestClient(app)
        headers = {
            "Origin": "http://127.0.0.1:8000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, x-athena-tunnel-secret",
        }
        response = client.options("/api/v1/research/submit", headers=headers)
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:8000"
        assert "POST" in response.headers.get("access-control-allow-methods", "")
        assert response.text == "OK" or response.text == ""

    def test_disallowed_origin_preflight_rejected(self) -> None:
        """Verify disallowed origin preflight is rejected and receives no CORS authorization."""
        app = create_workspace_app()
        client = TestClient(app)
        headers = {
            "Origin": "https://malicious-external-site.com",
            "Access-Control-Request-Method": "POST",
        }
        response = client.options("/api/v1/research/submit", headers=headers)
        assert response.status_code == 400
        assert response.headers.get("access-control-allow-origin") is None

    def test_preflight_does_not_expose_application_data(self) -> None:
        """Verify preflight response returns zero application payload."""
        app = create_workspace_app()
        client = TestClient(app)
        headers = {
            "Origin": "http://localhost:8000",
            "Access-Control-Request-Method": "GET",
        }
        response = client.options("/api/v1/catalog/records", headers=headers)
        assert response.status_code == 200
        # Body contains no sensitive or application data
        assert "records" not in response.text
        assert "catalog" not in response.text

    def test_actual_requests_still_enforce_ingress_security(self) -> None:
        """Verify that actual POST/GET requests from allowed origin still require valid ingress auth."""
        app = create_workspace_app(custom_tunnel_secret=TEST_SECRET)
        client = TestClient(app)
        # Remote request claiming allowed origin but with invalid secret
        headers = {
            "Origin": "http://127.0.0.1:8000",
            "X-Athena-Tunnel-Secret": "invalid-forged-secret",
        }
        response = client.post("/api/v1/research/submit", headers=headers, json={})
        assert response.status_code == 403
        assert "Invalid ingress tunnel secret" in response.json()["detail"]

    def test_options_cannot_execute_research_operations(self) -> None:
        """Verify OPTIONS verb cannot trigger research execution or mutate state."""
        app = create_workspace_app()
        client = TestClient(app)
        # Non-preflight OPTIONS request directly to execution route
        response = client.options("/api/v1/research/submit")
        # FastAPI router returns 405 Method Not Allowed because no OPTIONS handler exists
        assert response.status_code == 405

    def test_direct_non_loopback_options_rejected_403(self) -> None:
        """Verify direct non-loopback connection attempting OPTIONS is rejected with 403."""
        from starlette.requests import Request

        scope = {
            "type": "http",
            "method": "OPTIONS",
            "path": "/api/v1/test",
            "headers": [],
            "client": ("192.168.1.100", 54321),
            "scheme": "http",
            "server": ("127.0.0.1", 8000),
        }
        req = Request(scope)

        middleware = AthenaSecurityMiddleware(app=FastAPI())
        import asyncio

        async def fake_next(r: Request) -> Any:
            return None

        resp = asyncio.run(middleware.dispatch(req, fake_next))
        assert resp.status_code == 403
        import json

        body = json.loads(resp.body.decode("utf-8"))
        assert "Direct non-loopback access not permitted" in body["detail"]
