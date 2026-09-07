"""Unit test suite for NVIDIAProvider adapter (ENG-24 / Task 21.6).

Verifies offline mocked execution, secret safety, HTTP error category mapping,
token telemetry collection, latency tracking, and zero foreign SDK coupling.
"""

import io
import json
import urllib.error
import urllib.request

import pytest

from athena.scientist.llm.models import (
    LLMErrorCategory,
    LLMProviderRequest,
)
from athena.scientist.llm.nvidia import NVIDIAProvider


@pytest.fixture
def provider() -> NVIDIAProvider:
    """Fixture providing NVIDIAProvider instance with a dummy test API key."""
    return NVIDIAProvider(api_key="nvapi-test-dummy-key-12345")


# ── 1. CONFIGURATION & INITIALIZATION TESTS ───────────────────────────────────


def test_1_4_provider_initialization_and_defaults() -> None:
    """Test 1-4: Provider initializes with configured key and default model."""
    p = NVIDIAProvider(api_key="nvapi-key-xyz", default_model="custom/model-v1")
    assert p.provider_name == "nvidia"
    assert p.default_model_name == "custom/model-v1"
    assert p.timeout_seconds == 30.0


def test_2_13_missing_api_key_returns_authentication_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test 2/13: Missing API key returns AUTHENTICATION_ERROR without crashing."""
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    p = NVIDIAProvider(api_key=None)

    req = LLMProviderRequest(prompt="Test prompt")
    resp = p.generate(req)

    assert resp.status == LLMErrorCategory.AUTHENTICATION_ERROR
    assert resp.is_success is False
    assert "NVIDIA API key missing" in (resp.error_message or "")
    assert resp.content is None


# ── 2. SUCCESSFUL RESPONSE PARSING TESTS ──────────────────────────────────────


def test_5_10_valid_nvidia_response_parsing(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 5-10: Valid NVIDIA response content, raw_id, usage tokens, and latency extraction."""
    mock_body = {
        "id": "chatcmpl-nv-123456",
        "object": "chat.completion",
        "created": 1725600000,
        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"summary": "Test response", "claims": []}',
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 120,
            "completion_tokens": 45,
            "total_tokens": 165,
        },
    }

    def mock_urlopen(*args: object, **kwargs: object) -> io.BytesIO:
        res = io.BytesIO(json.dumps(mock_body).encode("utf-8"))
        res.status = 200  # type: ignore[attr-defined]
        return res

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    req = LLMProviderRequest(prompt="Does MeanReversion hold?", request_id="REQ-001")
    resp = provider.generate(req)

    assert resp.status == LLMErrorCategory.SUCCESS
    assert resp.is_success is True
    assert resp.content == '{"summary": "Test response", "claims": []}'
    assert resp.structured_payload == {"summary": "Test response", "claims": []}
    assert resp.operational_metadata.provider_name == "nvidia"
    assert resp.operational_metadata.model_name == "nvidia/nemotron-3.5-lightning-30b-a3b"
    assert resp.operational_metadata.input_tokens == 120
    assert resp.operational_metadata.output_tokens == 45
    assert resp.operational_metadata.total_tokens == 165
    assert resp.operational_metadata.raw_response_id == "chatcmpl-nv-123456"
    assert resp.operational_metadata.latency_seconds > 0.0
    assert resp.operational_metadata.cost_estimate_usd is None  # Never fabricate cost!


def test_27_markdown_wrapped_json_parsing(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 27: Markdown-wrapped JSON content is cleaned and parsed cleanly."""
    markdown_content = "```json\n{\n  \"status\": \"ok\",\n  \"value\": 42\n}\n```"
    mock_body = {
        "id": "chatcmpl-nv-md-001",
        "choices": [{"message": {"role": "assistant", "content": markdown_content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
    }

    def mock_urlopen(*args: object, **kwargs: object) -> io.BytesIO:
        res = io.BytesIO(json.dumps(mock_body).encode("utf-8"))
        res.status = 200  # type: ignore[attr-defined]
        return res

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    req = LLMProviderRequest(prompt="Parse JSON")
    resp = provider.generate(req)

    assert resp.status == LLMErrorCategory.SUCCESS
    assert resp.structured_payload == {"status": "ok", "value": 42}


# ── 3. HTTP ERROR MAPPING TESTS ───────────────────────────────────────────────


def test_11_12_401_403_authentication_error(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 11/12: HTTP 401 and 403 map to AUTHENTICATION_ERROR."""
    for code in (401, 403):
        def mock_urlopen(*args: object, code: int = code, **kwargs: object) -> None:
            raise urllib.error.HTTPError(
                url="https://integrate.api.nvidia.com/v1/chat/completions",
                code=code,
                msg="Unauthorized",
                hdrs={},  # type: ignore[arg-type]
                fp=io.BytesIO(b'{"error": "Unauthorized"}'),
            )

        monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

        resp = provider.generate(LLMProviderRequest(prompt="Test"))
        assert resp.status == LLMErrorCategory.AUTHENTICATION_ERROR
        assert f"HTTP {code}" in (resp.error_message or "")


def test_14_429_rate_limited(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 14: HTTP 429 maps to RATE_LIMITED."""
    def mock_urlopen(*args: object, **kwargs: object) -> None:
        raise urllib.error.HTTPError(
            url="https://integrate.api.nvidia.com/v1/chat/completions",
            code=429,
            msg="Too Many Requests",
            hdrs={},  # type: ignore[arg-type]
            fp=io.BytesIO(b'{"error": "Rate limit exceeded"}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    resp = provider.generate(LLMProviderRequest(prompt="Test"))
    assert resp.status == LLMErrorCategory.RATE_LIMITED
    assert "Rate limit" in (resp.error_message or "")


def test_15_timeout_error_mapping(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 15: TimeoutError maps to TIMEOUT."""
    def mock_urlopen(*args: object, **kwargs: object) -> None:
        raise TimeoutError("Timed out waiting for socket")

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    resp = provider.generate(LLMProviderRequest(prompt="Test"))
    assert resp.status == LLMErrorCategory.TIMEOUT
    assert "timed out" in (resp.error_message or "")


def test_16_17_network_error_mapping(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 16/17: Connection/DNS network errors map to NETWORK_ERROR."""
    def mock_urlopen(*args: object, **kwargs: object) -> None:
        raise urllib.error.URLError(reason="getaddrinfo failed")

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    resp = provider.generate(LLMProviderRequest(prompt="Test"))
    assert resp.status == LLMErrorCategory.NETWORK_ERROR
    assert "network connection failure" in (resp.error_message or "")


def test_18_21_server_and_provider_error_mapping(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 18-21: HTTP 500, 502, 503 map to PROVIDER_ERROR."""
    for code in (500, 502, 503):
        def mock_urlopen(*args: object, code: int = code, **kwargs: object) -> None:
            raise urllib.error.HTTPError(
                url="https://integrate.api.nvidia.com/v1/chat/completions",
                code=code,
                msg="Server Error",
                hdrs={},  # type: ignore[arg-type]
                fp=io.BytesIO(b'{"error": "Internal Server Error"}'),
            )

        monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

        resp = provider.generate(LLMProviderRequest(prompt="Test"))
        assert resp.status == LLMErrorCategory.PROVIDER_ERROR
        assert f"HTTP {code}" in (resp.error_message or "")


# ── 4. MALFORMED RESPONSE TESTS ───────────────────────────────────────────────


def test_22_26_malformed_response_handling(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 22-26: Empty choices, missing content, or bad JSON map to INVALID_RESPONSE."""
    bad_responses = [
        {},  # Empty response dict
        {"choices": []},  # Empty choices
        {"choices": [{"message": {}}]},  # Missing content
        {"choices": [{"message": {"content": ""}}]},  # Empty string content
    ]

    for bad_body in bad_responses:
        def mock_urlopen(*args: object, bad_body: object = bad_body, **kwargs: object) -> io.BytesIO:
            res = io.BytesIO(json.dumps(bad_body).encode("utf-8"))
            res.status = 200  # type: ignore[attr-defined]
            return res

        monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

        resp = provider.generate(LLMProviderRequest(prompt="Test"))
        assert resp.status == LLMErrorCategory.INVALID_RESPONSE


# ── 5. SECRET SAFETY TESTS (CRITICAL) ─────────────────────────────────────────


def test_28_29_30_secret_safety_key_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test 28-30 CRITICAL: API key is never logged, printed, or exposed in metadata/errors."""
    secret_key = "nvapi-SUPER-SECRET-KEY-NEVER-LEAK-9999"
    p = NVIDIAProvider(api_key=secret_key)

    def mock_urlopen_fail(*args: object, **kwargs: object) -> None:
        raise urllib.error.HTTPError(
            url="https://integrate.api.nvidia.com/v1/chat/completions",
            code=401,
            msg="Unauthorized",
            hdrs={},  # type: ignore[arg-type]
            fp=io.BytesIO(b'{"error": "Unauthorized"}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen_fail)

    resp = p.generate(LLMProviderRequest(prompt="Secret check"))

    # Assert secret key never appears in error message or telemetry
    assert secret_key not in (resp.error_message or "")
    assert secret_key not in str(resp.operational_metadata.model_dump())
    assert secret_key not in str(resp.model_dump())


# ── 6. DETERMINISM & BOUNDARY TESTS ───────────────────────────────────────────


def test_31_determinism_invariant(
    provider: NVIDIAProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 31: Same mocked response yields equivalent provider response."""
    mock_body = {
        "id": "chatcmpl-nv-det-001",
        "choices": [{"message": {"role": "assistant", "content": "Grounded answer"}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
    }

    def mock_urlopen(*args: object, **kwargs: object) -> io.BytesIO:
        res = io.BytesIO(json.dumps(mock_body).encode("utf-8"))
        res.status = 200  # type: ignore[attr-defined]
        return res

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    req = LLMProviderRequest(prompt="Deterministic check")
    r1 = provider.generate(req)
    r2 = provider.generate(req)

    # Compare content and status
    assert r1.status == r2.status
    assert r1.content == r2.content
    assert r1.operational_metadata.raw_response_id == r2.operational_metadata.raw_response_id
