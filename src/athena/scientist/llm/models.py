"""Data models and contract definitions for optional LLM Scientist integration (ENG-18 / Task 21.1).

Defines provider-neutral request, response, error categories, and operational metadata containers.
Strictly separates operational LLM telemetry from empirical quantitative research metrics.
"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class LLMErrorCategory(StrEnum):
    """Categorized status and error classifications for LLM provider operations."""

    SUCCESS = "SUCCESS"
    UNAVAILABLE = "UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


class LLMOperationalMetadata(BaseModel):
    """Provider-neutral operational telemetry for LLM requests.

    IMPORTANT: Operational metrics (tokens, latency, prompt version, estimated cost)
    must NEVER be mixed with empirical research performance metrics (Sharpe, DSR, Drawdown).
    """

    provider_name: str = Field(description="Name of the provider (e.g. 'openai', 'ollama', 'fake')")
    model_name: str = Field(description="Name of target model (e.g. 'gpt-4o', 'llama3.2')")
    prompt_template_version: str = Field(default="v1.0", description="Version of prompt template")
    latency_seconds: float = Field(default=0.0, ge=0.0, description="Round-trip request latency in seconds")
    input_tokens: int | None = Field(default=None, ge=0, description="Input token count")
    output_tokens: int | None = Field(default=None, ge=0, description="Output token count")
    total_tokens: int | None = Field(default=None, ge=0, description="Total token count")
    request_id: str | None = Field(default=None, description="Unique tracking identifier")
    raw_response_id: str | None = Field(default=None, description="Provider raw response ID")
    cost_estimate_usd: float | None = Field(default=None, ge=0.0, description="Estimated request cost in USD")


class LLMProviderRequest(BaseModel):
    """Provider-neutral request container for LLM Scientist reasoning."""

    prompt: str = Field(description="Formatted user research prompt")
    system_instruction: str | None = Field(default=None, description="Optional system instruction")
    context_data: dict[str, Any] = Field(default_factory=dict, description="Bounded evidence context payload")
    model_name: str | None = Field(default=None, description="Optional target model identifier")
    temperature: float = Field(default=0.0, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: int | None = Field(default=None, gt=0, description="Optional max response token limit")
    request_id: str | None = Field(default=None, description="Unique tracking identifier for request")


class LLMProviderResponse(BaseModel):
    """Provider-neutral response container for LLM Scientist reasoning."""

    status: LLMErrorCategory = Field(description="Outcome status of LLM provider call")
    content: str | None = Field(default=None, description="Raw text response if status is SUCCESS")
    structured_payload: dict[str, Any] | None = Field(
        default=None, description="Parsed JSON structured payload if available"
    )
    error_message: str | None = Field(default=None, description="Human-readable error details if status != SUCCESS")
    operational_metadata: LLMOperationalMetadata = Field(description="Telemetry and operational tracking metadata")

    @property
    def is_success(self) -> bool:
        """Return True if request succeeded cleanly."""
        return self.status == LLMErrorCategory.SUCCESS
