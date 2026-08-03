"""Report Section Registry and Generators for ATHENA v2.

Provides an open/closed plugin architecture allowing additional report sections
to be registered and rendered without modifying core report engine facade.
"""

from abc import ABC, abstractmethod
from typing import Any

from athena.reporting.models import EnhancedReportData


class AbstractReportSectionGenerator(ABC):
    """Abstract base protocol for quantitative report section generators."""

    @property
    @abstractmethod
    def section_name(self) -> str:
        """Return unique section identification key."""
        pass

    @abstractmethod
    def generate(self, data: EnhancedReportData) -> dict[str, Any]:
        """Generate structured section dictionary output."""
        pass


class ReportSectionRegistry:
    """Registry for managing pluggable report section generators."""

    def __init__(self) -> None:
        self._generators: dict[str, AbstractReportSectionGenerator] = {}

    def register(self, generator: AbstractReportSectionGenerator) -> None:
        """Register a section generator instance."""
        self._generators[generator.section_name] = generator

    def unregister(self, section_name: str) -> None:
        """Remove a section generator by name."""
        self._generators.pop(section_name, None)

    def get_generator(self, section_name: str) -> AbstractReportSectionGenerator | None:
        """Retrieve registered generator by name."""
        return self._generators.get(section_name)

    def list_sections(self) -> list[str]:
        """Return list of registered section names."""
        return list(self._generators.keys())

    def generate_all_sections(self, data: EnhancedReportData) -> dict[str, dict[str, Any]]:
        """Generate section outputs across all registered generators."""
        return {name: gen.generate(data) for name, gen in self._generators.items()}
