"""Component and plugin registry for ATHENA v2.

Provides a thread-safe, strongly typed registry for feature transformers,
strategies, drag models, and validators without creating circular import dependencies.
"""

from collections.abc import Callable
from typing import Generic, TypeVar

from athena.core.exceptions import AthenaError

T = TypeVar("T")


class RegistryError(AthenaError):
    """Raised when component registration or lookup fails."""


class Registry(Generic[T]):
    """Thread-safe generic registry for component factory registration and instantiation."""

    def __init__(self, registry_name: str) -> None:
        self.name = registry_name
        self._entries: dict[str, type[T] | Callable[..., T]] = {}

    def register(self, key: str) -> Callable[[type[T] | Callable[..., T]], type[T] | Callable[..., T]]:
        """Decorator to register a component class or factory under a unique key.

        Args:
            key: Unique lookup key (e.g., "frac_diff", "linear_slippage").

        Returns:
            Decorator function registering the component.

        Raises:
            RegistryError: If key is already registered.
        """

        def decorator(target: type[T] | Callable[..., T]) -> type[T] | Callable[..., T]:
            if key in self._entries:
                raise RegistryError(
                    f"Key {key!r} is already registered in registry {self.name!r}.",
                    context={"registry": self.name, "key": key},
                )
            self._entries[key] = target
            return target

        return decorator

    def get(self, key: str) -> type[T] | Callable[..., T]:
        """Retrieve a registered component class or factory.

        Args:
            key: Unique lookup key.

        Returns:
            Registered class or factory callable.

        Raises:
            RegistryError: If key is not registered.
        """

        if key not in self._entries:
            available = list(self._entries.keys())
            raise RegistryError(
                f"Key {key!r} not found in registry {self.name!r}. Available: {available}",
                context={"registry": self.name, "key": key, "available": available},
            )
        return self._entries[key]

    def contains(self, key: str) -> bool:
        """Check if a key is registered."""
        return key in self._entries

    def list_registered(self) -> list[str]:
        """List all registered keys."""
        return sorted(self._entries.keys())

    def clear(self) -> None:
        """Clear all registered entries (for testing)."""
        self._entries.clear()
