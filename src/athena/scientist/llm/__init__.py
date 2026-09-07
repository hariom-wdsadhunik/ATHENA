"""Optional LLM Scientist Provider Interface & Contract Package (ENG-18 / Task 21.1)."""

from athena.scientist.llm.models import (
    LLMErrorCategory,
    LLMOperationalMetadata,
    LLMProviderRequest,
    LLMProviderResponse,
)
from athena.scientist.llm.nvidia import NVIDIAProvider
from athena.scientist.llm.provider import AbstractLLMProvider
from athena.scientist.llm.response import (
    ClaimType,
    MetricClaim,
    ModelUncertainty,
    ProposedLLMExperiment,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
    UncertaintyLevel,
)

__all__ = [
    "AbstractLLMProvider",
    "ClaimType",
    "LLMErrorCategory",
    "LLMOperationalMetadata",
    "LLMProviderRequest",
    "LLMProviderResponse",
    "MetricClaim",
    "ModelUncertainty",
    "NVIDIAProvider",
    "ProposedLLMExperiment",
    "ScientistClaim",
    "ScientistLLMResponse",
    "ScientistResponseStatus",
    "UncertaintyLevel",
]
