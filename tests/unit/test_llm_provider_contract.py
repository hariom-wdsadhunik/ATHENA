"""Unit tests for optional LLM Scientist Provider Contract (ENG-18 / Task 21.1).

Test Coverage:
  1. AbstractLLMProvider contract fulfillment via FakeLLMProvider
  2. Successful LLM request and response serialization round-trip
  3. Distinguishable representation of all 9 LLM failure categories
  4. Operational metadata isolation (zero contamination of empirical Sharpe/DSR metrics)
  5. Fallback signaling (is_success boolean helper)
"""

from typing import Any

import pytest
from pydantic import ValidationError

from athena.scientist.llm import (
    AbstractLLMProvider,
    LLMErrorCategory,
    LLMOperationalMetadata,
    LLMProviderRequest,
    LLMProviderResponse,
)


class FakeLLMProvider(AbstractLLMProvider):
    """Test implementation of AbstractLLMProvider for contract verification."""

    def __init__(
        self,
        mode: LLMErrorCategory = LLMErrorCategory.SUCCESS,
        canned_content: str = "Fake reasoning output",
        canned_structured: dict[str, Any] | None = None,
    ) -> None:
        self._mode = mode
        self._canned_content = canned_content
        self._canned_structured = canned_structured or {"reasoning": "Fake reasoning"}

    @property
    def provider_name(self) -> str:
        return "fake_provider"

    @property
    def default_model_name(self) -> str:
        return "fake-model-v1"

    def generate(self, request: LLMProviderRequest) -> LLMProviderResponse:
        model = request.model_name or self.default_model_name
        metadata = LLMOperationalMetadata(
            provider_name=self.provider_name,
            model_name=model,
            latency_seconds=0.05,
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            request_id=request.request_id,
            cost_estimate_usd=0.001,
        )

        if self._mode == LLMErrorCategory.SUCCESS:
            return LLMProviderResponse(
                status=LLMErrorCategory.SUCCESS,
                content=self._canned_content,
                structured_payload=self._canned_structured,
                operational_metadata=metadata,
            )
        else:
            return LLMProviderResponse(
                status=self._mode,
                error_message=f"Simulated failure: {self._mode.value}",
                operational_metadata=metadata,
            )


class TestLLMProviderContract:
    """Verify provider contract specifications and error semantics."""

    def test_successful_request_response_flow(self) -> None:
        provider = FakeLLMProvider(mode=LLMErrorCategory.SUCCESS)
        request = LLMProviderRequest(
            prompt="Analyze BTC 1m mean reversion alpha",
            system_instruction="You are ATHENA AI Scientist",
            request_id="REQ_TEST_001",
        )

        response = provider.generate(request)

        assert response.is_success is True
        assert response.status == LLMErrorCategory.SUCCESS
        assert response.content == "Fake reasoning output"
        assert response.structured_payload == {"reasoning": "Fake reasoning"}
        assert response.operational_metadata.provider_name == "fake_provider"
        assert response.operational_metadata.model_name == "fake-model-v1"
        assert response.operational_metadata.total_tokens == 150
        assert response.operational_metadata.cost_estimate_usd == 0.001

    @pytest.mark.parametrize(
        "error_category",
        [
            LLMErrorCategory.UNAVAILABLE,
            LLMErrorCategory.TIMEOUT,
            LLMErrorCategory.RATE_LIMITED,
            LLMErrorCategory.AUTHENTICATION_ERROR,
            LLMErrorCategory.NETWORK_ERROR,
            LLMErrorCategory.INVALID_RESPONSE,
            LLMErrorCategory.PROVIDER_ERROR,
            LLMErrorCategory.UNKNOWN_ERROR,
        ],
    )
    def test_all_failure_categories_distinguishable(self, error_category: LLMErrorCategory) -> None:
        provider = FakeLLMProvider(mode=error_category)
        request = LLMProviderRequest(prompt="Test prompt", request_id="REQ_FAIL")

        response = provider.generate(request)

        assert response.is_success is False
        assert response.status == error_category
        assert response.content is None
        assert response.structured_payload is None
        assert response.error_message is not None
        assert "Simulated failure" in response.error_message

    def test_operational_metadata_isolation(self) -> None:
        """Verify operational metadata does not pollute empirical research metrics."""
        metadata = LLMOperationalMetadata(
            provider_name="openai",
            model_name="gpt-4o",
            latency_seconds=1.2,
            input_tokens=500,
            output_tokens=200,
            total_tokens=700,
        )

        d = metadata.model_dump()
        # Verify empirical backtesting metric keys are NOT present
        assert "sharpe_ratio" not in d
        assert "deflated_sharpe_ratio" not in d
        assert "max_drawdown" not in d
        assert "win_rate" not in d

        # Operational keys present
        assert d["provider_name"] == "openai"
        assert d["total_tokens"] == 700

    def test_request_validation_bounds(self) -> None:
        # Temperature out of bounds (> 2.0)
        with pytest.raises(ValidationError):
            LLMProviderRequest(prompt="Test", temperature=2.5)

        # Max tokens non-positive (0)
        with pytest.raises(ValidationError):
            LLMProviderRequest(prompt="Test", max_tokens=0)

    def test_json_serialization_round_trip(self) -> None:
        metadata = LLMOperationalMetadata(
            provider_name="ollama",
            model_name="llama3.2",
            latency_seconds=0.3,
            input_tokens=150,
            output_tokens=75,
            total_tokens=225,
            cost_estimate_usd=0.0,
        )

        response = LLMProviderResponse(
            status=LLMErrorCategory.SUCCESS,
            content="Reasoning text",
            structured_payload={"hypothesis": "MeanReversionAlpha"},
            operational_metadata=metadata,
        )

        json_str = response.model_dump_json()
        deserialized = LLMProviderResponse.model_validate_json(json_str)

        assert deserialized.status == LLMErrorCategory.SUCCESS
        assert deserialized.content == "Reasoning text"
        assert deserialized.structured_payload == {"hypothesis": "MeanReversionAlpha"}
        assert deserialized.operational_metadata.model_name == "llama3.2"
