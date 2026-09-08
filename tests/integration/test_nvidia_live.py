"""Opt-in live integration smoke test for NVIDIA NIM hosted API (ENG-24 / Task 21.6).

IMPORTANT:
This test is OPT-IN ONLY and requires explicit invocation:
    python -m pytest tests/integration/test_nvidia_live.py -m live_nvidia

It is decorated with `@pytest.mark.live_nvidia` and automatically skips if `NVIDIA_API_KEY`
is not set in the process environment. It NEVER runs during standard offline `pytest` execution.
Sends a minimal non-sensitive test payload to verify API reachability, authentication, and output parsing.
"""

import os

import pytest

from athena.scientist.llm.models import (
    LLMErrorCategory,
    LLMProviderRequest,
)
from athena.scientist.llm.nvidia import NVIDIAProvider


@pytest.mark.live_nvidia
@pytest.mark.skipif(
    not os.getenv("NVIDIA_API_KEY") or os.getenv("NVIDIA_API_KEY", "").startswith("nvapi-your-nvidia-api-key"),
    reason="NVIDIA_API_KEY environment variable not set or contains placeholder. Live NVIDIA smoke test skipped.",
)
def test_nvidia_live_api_smoke_test() -> None:
    """Opt-in live smoke test asserting NVIDIA hosted NIM endpoint reachability."""
    api_key = os.getenv("NVIDIA_API_KEY")
    assert api_key is not None, "NVIDIA_API_KEY environment variable is required for live smoke test"

    provider = NVIDIAProvider(
        api_key=api_key,
        default_model="nvidia/nemotron-3.5-lightning-30b-a3b",
        timeout_seconds=15.0,
    )

    # Minimal non-sensitive test prompt requesting JSON structure
    req = LLMProviderRequest(
        prompt="Respond with a JSON object strictly matching: {\"status\": \"ok\", \"message\": \"NIM connectivity test passed\"}",
        temperature=0.0,
        max_tokens=50,
        request_id="LIVE-SMOKE-TEST-001",
    )

    resp = provider.generate(req)

    # Secret safety check: Ensure real API key is never exposed in output
    assert api_key not in (resp.error_message or "")
    assert api_key not in str(resp.operational_metadata.model_dump())

    # Assert clean HTTP connectivity & response parsing
    assert resp.status == LLMErrorCategory.SUCCESS, f"Live NVIDIA call failed: {resp.error_message}"
    assert resp.is_success is True
    assert resp.content is not None and len(resp.content) > 0
    assert resp.operational_metadata.provider_name == "nvidia"
    assert resp.operational_metadata.latency_seconds > 0.0
    assert resp.operational_metadata.cost_estimate_usd is None  # Zero cost fabrication
