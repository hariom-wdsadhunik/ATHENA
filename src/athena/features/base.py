"""Abstract base classes and data containers for Feature Engine."""

from abc import ABC, abstractmethod
from typing import cast

import pyarrow as pa


class FeatureMatrix:
    """Immutable container wrapping PyArrow Table holding extracted features and metadata."""

    def __init__(self, table: pa.Table) -> None:
        self.table = table

    @property
    def column_names(self) -> list[str]:
        """Return list of column names in the FeatureMatrix."""
        return cast(list[str], list(self.table.column_names))

    @property
    def num_rows(self) -> int:
        """Return row count of FeatureMatrix."""
        return cast(int, self.table.num_rows)

    @property
    def num_features(self) -> int:
        """Return count of computed feature columns (excluding baseline OHLCV fields)."""
        base_cols = {"timestamp", "symbol", "open", "high", "low", "close", "volume"}
        return sum(1 for col in self.column_names if col not in base_cols)

    def get_feature(self, name: str) -> pa.ChunkedArray:
        """Retrieve a feature array by column name."""
        return cast(pa.ChunkedArray, self.table[name])


class AbstractFeatureTransformer(ABC):
    """Abstract base class for all quantitative feature transformers."""

    def __init__(self, name: str, category: str, lookback_window: int = 1) -> None:
        self.name = name
        self.category = category
        self.lookback_window = lookback_window

    @abstractmethod
    def transform(self, table: pa.Table) -> pa.Array:
        """Transform input OHLCV PyArrow table into a single PyArrow feature array."""
        pass
