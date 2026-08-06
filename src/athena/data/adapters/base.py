"""Base Abstract Adapter Interface for ATHENA Data Ingestion.

Defines the Open/Closed extensible interface for source-specific CSV parsing.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa


@dataclass(frozen=True)
class SourceConfig:
    """Configuration metadata for raw data source parsing."""

    source_type: str
    symbol: str
    timeframe: str
    asset_class: str
    encoding: str = "utf-8"
    delimiter: str = ","
    has_header: bool = True


class AbstractDataAdapter(ABC):
    """Abstract polymorphic interface for all source market data adapters."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def parse_csv(self, source_path: Path, config: SourceConfig) -> pa.Table:
        """Parse raw source CSV file into standard ATHENA OHLCV PyArrow Table.

        Args:
            source_path: Path to raw source file.
            config: Source parsing configuration.

        Returns:
            PyArrow Table conforming to OHLCV_PYARROW_SCHEMA.

        Raises:
            DataIngestionError: If file cannot be read or parsed.
        """
        pass
