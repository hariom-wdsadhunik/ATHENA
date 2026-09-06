"""Abstract base interface for optional LLM reasoning providers (ENG-18 / Task 21.1).

Defines the contract boundary separating core ATHENA research engines from
provider-specific API implementations or external SDK dependencies.
"""

from abc import ABC, abstractmethod

from athena.scientist.llm.models import LLMProviderRequest, LLMProviderResponse


class AbstractLLMProvider(ABC):
    """Abstract base interface for optional LLM reasoning providers.

    Guarantees strict isolation between core ATHENA research engines
    and provider-specific API calls or SDK dependencies.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return canonical provider identifier (e.g. 'openai', 'ollama', 'fake')."""
        pass

    @property
    @abstractmethod
    def default_model_name(self) -> str:
        """Return default model name configured for this provider."""
        pass

    @abstractmethod
    def generate(self, request: LLMProviderRequest) -> LLMProviderResponse:
        """Execute structured reasoning request and return LLMProviderResponse.

        Must handle network/timeout/parsing errors gracefully and return
        an LLMProviderResponse with appropriate status enum rather than
        raising unhandled exceptions to callers.
        """
        pass
