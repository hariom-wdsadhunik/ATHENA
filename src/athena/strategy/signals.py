"""Reference quantitative strategy implementations for ATHENA v2."""

import numpy as np
import pyarrow as pa

from athena.core.exceptions import StrategyExecutionError
from athena.core.registry import Registry
from athena.features.base import FeatureMatrix
from athena.strategy.base import AbstractStrategy

STRATEGY_REGISTRY = Registry[type[AbstractStrategy]]("strategies")


@STRATEGY_REGISTRY.register("MeanReversionStrategy")
class MeanReversionStrategy(AbstractStrategy):
    """Mean-reversion alpha strategy using rolling Z-score feature thresholds."""

    def __init__(self, zscore_col: str = "zscore_20", entry_threshold: float = 2.0) -> None:
        super().__init__(name="MeanReversionStrategy", parameters={"zscore_col": zscore_col, "entry_threshold": entry_threshold})
        self.zscore_col = zscore_col
        self.entry_threshold = entry_threshold

    def compute_weights(self, feature_matrix: FeatureMatrix) -> pa.Array:
        if self.zscore_col not in feature_matrix.column_names:
            raise StrategyExecutionError(f"Required Z-score column '{self.zscore_col}' not found in FeatureMatrix.")

        z_scores = feature_matrix.get_feature(self.zscore_col).to_numpy()
        weights = np.zeros(len(z_scores), dtype=np.float64)

        for i in range(len(z_scores)):
            z = z_scores[i]
            if np.isnan(z):
                weights[i] = 0.0
            elif z > self.entry_threshold:
                weights[i] = -1.0
            elif z < -self.entry_threshold:
                weights[i] = 1.0
            else:
                weights[i] = 0.0

        return pa.array(weights, type=pa.float64())


@STRATEGY_REGISTRY.register("TrendFollowingStrategy")
class TrendFollowingStrategy(AbstractStrategy):
    """Trend-following alpha strategy using fractionally differenced or trend feature direction."""

    def __init__(self, feature_col: str = "frac_diff_0.4") -> None:
        super().__init__(name="TrendFollowingStrategy", parameters={"feature_col": feature_col})
        self.feature_col = feature_col

    def compute_weights(self, feature_matrix: FeatureMatrix) -> pa.Array:
        if self.feature_col not in feature_matrix.column_names:
            raise StrategyExecutionError(f"Required feature column '{self.feature_col}' not found in FeatureMatrix.")

        vals = feature_matrix.get_feature(self.feature_col).to_numpy()
        weights = np.zeros(len(vals), dtype=np.float64)

        for i in range(len(vals)):
            val = vals[i]
            if np.isnan(val):
                weights[i] = 0.0
            elif val > 0:
                weights[i] = 1.0
            elif val < 0:
                weights[i] = -1.0
            else:
                weights[i] = 0.0

        return pa.array(weights, type=pa.float64())
