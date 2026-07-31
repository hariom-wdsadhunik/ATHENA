"""Core abstract interfaces for ATHENA v2 components.

Defines structural protocols and abstract base interfaces enforced across all layers.
"""

from abc import ABC, abstractmethod
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SerializableInterface(Protocol):
    """Protocol for components capable of JSON/dict serialization."""

    def to_dict(self) -> dict[str, Any]:
        """Serialize component state to a dictionary."""
        ...

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Any:
        """Instantiate component from a dictionary."""
        ...


class ComponentInterface(ABC):
    """Abstract base class for all registered ATHENA pipeline components."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique component registration name."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Component semantic version string."""


class LifecycleInterface(ABC):
    """Interface for components requiring explicit initialization and shutdown."""

    @abstractmethod
    def initialize(self) -> None:
        """Initialize resources, connections, or state."""

    @abstractmethod
    def shutdown(self) -> None:
        """Release resources cleanly."""
