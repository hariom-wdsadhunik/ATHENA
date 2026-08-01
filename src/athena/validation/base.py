"""Base validator abstraction for ATHENA v2 quantitative research engines."""

from abc import ABC, abstractmethod
from typing import Any


class AbstractValidator(ABC):
    """Abstract base class for all quantitative validation engines."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def validate(self, *args: Any, **kwargs: Any) -> Any:
        """Execute validation engine workflow."""
        pass
