"""Monadic Result type (Result[T, E]) for functional error handling.

Encapsulates success (Ok[T]) or failure (Err[E]) without throwing exceptions
in inner loops or data parsing pipelines.
"""

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

T = TypeVar("T", covariant=True)
E = TypeVar("E", covariant=True)
U = TypeVar("U")


@dataclass(frozen=True)
class Ok(Generic[T]):
    """Represents a successful operation carrying a value."""

    _value: T

    @property
    def value(self) -> T:
        """Return the contained value."""
        return self._value

    def is_ok(self) -> bool:
        """Return True for Ok."""
        return True

    def is_err(self) -> bool:
        """Return False for Ok."""
        return False

    def unwrap(self) -> T:
        """Unwrap and return the contained value."""
        return self._value

    def unwrap_or(self, default: Any) -> T:
        """Return the contained value, ignoring default."""
        return self._value


@dataclass(frozen=True)
class Err(Generic[E]):
    """Represents a failed operation carrying an error."""

    _error: E

    @property
    def error(self) -> E:
        """Return the contained error."""
        return self._error

    def is_ok(self) -> bool:
        """Return False for Err."""
        return False

    def is_err(self) -> bool:
        """Return True for Err."""
        return True

    def unwrap(self) -> None:
        """Raise RuntimeError when unwrapping an Err."""
        raise RuntimeError(f"Called unwrap() on Err value: {self._error!r}")

    def unwrap_or(self, default: U) -> U:
        """Return default when unwrapping an Err."""
        return default


Result = Ok[T] | Err[E]
