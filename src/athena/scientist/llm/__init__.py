"""Optional LLM Scientist Provider Interface & Contract Package (ENG-18 / Task 21.1)."""

from athena.scientist.llm.models import (
    LLMErrorCategory,
    LLMOperationalMetadata,
    LLMProviderRequest,
    LLMProviderResponse,
)
from athena.scientist.llm.provider import AbstractLLMProvider

__all__ = [
    "AbstractLLMProvider",
    "LLMErrorCategory",
    "LLMOperationalMetadata",
    "LLMProviderRequest",
    "LLMProviderResponse",
]
