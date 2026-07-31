"""Abstract Strategy interfaces and SignalDataFrame container for ATHENA v2."""

from abc import ABC, abstractmethod
from typing import Any, cast

import pyarrow as pa

from athena.core.exceptions import StrategyExecutionError
from athena.features.base import FeatureMatrix


class SignalDataFrame:
    """Immutable PyArrow table wrapper storing alpha target weights in [-1.0, 1.0]."""

    def __init__(self, table: pa.Table) -> None:
        self._validate_schema(table)
        self.table = table

    def _validate_schema(self, table: pa.Table) -> None:
        actual_fields = set(table.column_names)
        if "timestamp" not in actual_fields:
            raise StrategyExecutionError("SignalDataFrame table missing required column: 'timestamp'")

        if "weight" not in actual_fields and "target_weight" not in actual_fields:
            raise StrategyExecutionError(
                "SignalDataFrame table missing required weight column ('weight' or 'target_weight')"
            )

        weight_col_name = "weight" if "weight" in actual_fields else "target_weight"
        weights = table[weight_col_name].to_numpy()
        valid_weights = weights[~pa.compute.is_nan(table[weight_col_name]).to_numpy()]
        if len(valid_weights) > 0:
            max_w = float(valid_weights.max())
            min_w = float(valid_weights.min())
            if max_w > 1.000001 or min_w < -1.000001:
                raise StrategyExecutionError(
                    f"Target weights out of bounds [-1.0, 1.0]: min={min_w}, max={max_w}"
                )

    @property
    def num_rows(self) -> int:
        """Return row count of signal dataframe."""
        return cast(int, self.table.num_rows)

    def get_weights(self) -> pa.Array:
        """Return target weight PyArrow array."""
        if "weight" in self.table.column_names:
            return cast(pa.Array, self.table["weight"])
        return cast(pa.Array, self.table["target_weight"])


class AbstractStrategy(ABC):
    """Abstract base class for all quantitative signal generation strategies."""

    def __init__(self, name: str, parameters: dict[str, Any] | None = None) -> None:
        self.name = name
        self.parameters = parameters or {}

    @abstractmethod
    def compute_weights(self, feature_matrix: FeatureMatrix) -> pa.Array:
        """Calculate raw target position weights given an input FeatureMatrix."""
        pass

    def generate_signals(self, feature_matrix: FeatureMatrix) -> SignalDataFrame:
        """Execute strategy to produce an immutable SignalDataFrame."""
        weights_array = self.compute_weights(feature_matrix)
        timestamps = feature_matrix.table["timestamp"]
        symbols = feature_matrix.table["symbol"]

        table = pa.Table.from_arrays(
            [timestamps, symbols, weights_array],
            names=["timestamp", "symbol", "weight"],
        )
        return SignalDataFrame(table)
