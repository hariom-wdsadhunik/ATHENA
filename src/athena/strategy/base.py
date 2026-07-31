"""Base classes and signal container abstractions for ATHENA v2 Strategy SDK.

Defines AbstractStrategy base class and SignalDataFrame table container.
"""

from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from athena.core.exceptions import StrategyExecutionError
from athena.features.base import FeatureMatrix


class SignalDataFrame:
    """Immutable container wrapping a PyArrow signal table."""

    def __init__(self, table: pa.Table) -> None:
        self._table = table
        self._validate_schema()

    def _validate_schema(self) -> None:
        """Verify signal table contains timestamp, symbol, and weight columns."""
        for col in ["timestamp", "symbol", "weight"]:
            if col not in self._table.column_names:
                raise StrategyExecutionError(f"Signal table missing required column: {col}")

        # Validate weight bounds in [-1.0, 1.0] and absence of NaNs
        weights = self._table["weight"].to_numpy()
        if np.any(np.isnan(weights)) or np.any(np.isinf(weights)):
            raise StrategyExecutionError("Signal weights contain NaN or Infinite values.")

        if np.any(weights < -1.0) or np.any(weights > 1.0):
            invalid_min = float(np.min(weights))
            invalid_max = float(np.max(weights))
            raise StrategyExecutionError(
                f"Signal weights out of bounds [-1.0, 1.0]: min={invalid_min}, max={invalid_max}",
                context={"min_weight": invalid_min, "max_weight": invalid_max},
            )

    @property
    def table(self) -> pa.Table:
        """Return underlying PyArrow signal table."""
        return self._table

    @property
    def num_rows(self) -> int:
        """Return number of signal rows."""
        return self._table.num_rows

    def to_dict(self) -> dict[str, Any]:
        """Convert signal table metadata summary to dictionary."""
        return {
            "num_rows": self.num_rows,
            "columns": self._table.column_names,
        }


class AbstractStrategy(ABC):
    """Abstract base class for quantitative alpha generation algorithms."""

    def __init__(self, name: str, parameters: dict[str, Any] | None = None) -> None:
        self._name = name
        self._parameters = parameters or {}

    @property
    def name(self) -> str:
        """Unique strategy algorithm name."""
        return self._name

    @property
    def parameters(self) -> dict[str, Any]:
        """Strategy hyperparameters."""
        return self._parameters

    @abstractmethod
    def compute_weights(self, feature_matrix: FeatureMatrix) -> pa.Array:
        """Compute target position weights in [-1.0, 1.0] from feature matrix.

        Args:
            feature_matrix: FeatureMatrix calculated by FeaturePipeline.

        Returns:
            PyArrow Array of float64 weights matching feature matrix row count.
        """

    def generate_signals(self, feature_matrix: FeatureMatrix) -> SignalDataFrame:
        """Generate validated SignalDataFrame from input FeatureMatrix.

        Args:
            feature_matrix: Calculated FeatureMatrix up to current time step.

        Returns:
            Validated SignalDataFrame container.

        Raises:
            StrategyExecutionError: If signal computation fails or violates weight bounds [-1.0, 1.0].
        """

        if feature_matrix.num_rows == 0:
            raise StrategyExecutionError("Cannot generate signals on empty FeatureMatrix.")

        try:
            weights_array = self.compute_weights(feature_matrix)
        except Exception as err:
            raise StrategyExecutionError(f"Strategy '{self.name}' compute_weights failed: {err}") from err

        signal_table = pa.Table.from_arrays(
            [
                feature_matrix.table["timestamp"],
                feature_matrix.table["symbol"],
                weights_array,
            ],
            names=["timestamp", "symbol", "weight"],
        )

        return SignalDataFrame(signal_table)
