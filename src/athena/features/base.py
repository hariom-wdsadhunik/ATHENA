"""Base classes and feature matrix abstractions for ATHENA v2.

Defines FeatureMatrix container and AbstractFeatureTransformer base class.
"""

from abc import ABC, abstractmethod
from typing import Any

import pyarrow as pa

from athena.core.types import Symbol


class FeatureMatrix:
    """Immutable container wrapping a PyArrow feature table."""

    def __init__(self, table: pa.Table) -> None:
        self._table = table

    @property
    def table(self) -> pa.Table:
        """Return the underlying PyArrow table."""
        return self._table

    @property
    def column_names(self) -> list[str]:
        """Return list of column names in the feature matrix."""
        return self._table.column_names

    @property
    def num_rows(self) -> int:
        """Return total number of rows."""
        return self._table.num_rows

    @property
    def num_features(self) -> int:
        """Return total number of extracted feature columns (excluding standard OHLCV columns)."""
        excluded = {"timestamp", "symbol", "open", "high", "low", "close", "volume"}
        return len([c for c in self._table.column_names if c not in excluded])

    def get_feature(self, feature_name: str) -> pa.ChunkedArray:
        """Retrieve a specific feature column by name."""
        return self._table[feature_name]

    def to_dict(self) -> dict[str, Any]:
        """Convert metadata summary to dictionary."""
        return {
            "num_rows": self.num_rows,
            "num_features": self.num_features,
            "columns": self.column_names,
        }


class AbstractFeatureTransformer(ABC):
    """Abstract base class for all quantitative feature transformers."""

    def __init__(self, name: str, category: str, lookback_window: int) -> None:
        self._name = name
        self._category = category
        self._lookback_window = lookback_window

    @property
    def name(self) -> str:
        """Unique feature transformer instance name."""
        return self._name

    @property
    def category(self) -> str:
        """Feature category (e.g., 'volatility', 'momentum', 'fractional_diff')."""
        return self._category

    @property
    def lookback_window(self) -> int:
        """Required historical bars lookback window."""
        return self._lookback_window

    @abstractmethod
    def transform(self, table: pa.Table) -> pa.Array | pa.ChunkedArray:
        """Transform input PyArrow OHLCV table into a feature column array.

        Args:
            table: Input PyArrow table matching OHLCV schema.

        Returns:
            PyArrow Array/ChunkedArray containing computed float64 feature values.
        """
