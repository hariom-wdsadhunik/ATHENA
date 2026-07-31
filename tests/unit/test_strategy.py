"""Unit tests for ATHENA v2 strategy SDK (athena.strategy)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import StrategyExecutionError
from athena.features import FeatureMatrix
from athena.strategy import (
    AbstractStrategy,
    MeanReversionStrategy,
    SignalDataFrame,
    TrendFollowingStrategy,
)


@pytest.fixture
def sample_feature_matrix() -> FeatureMatrix:
    """Fixture producing a FeatureMatrix with Z-score and FracDiff columns."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(10)]
    symbols = ["BTC-USDT"] * 10

    opens = [100.0] * 10
    highs = [105.0] * 10
    lows = [95.0] * 10
    closes = [102.0] * 10
    volumes = [50.0] * 10

    # Z-scores: mix of oversold (-2.5), normal (0.0), overbought (2.5), and NaN
    zscores = [np.nan, 0.0, -2.5, 2.5, 0.0, -3.0, 3.0, 0.5, -0.5, 0.0]
    frac_diffs = [np.nan, -0.5, -0.1, 0.2, 0.5, 0.1, -0.2, -0.3, 0.4, 0.0]

    table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
            pa.array(zscores, type=pa.float64()),
            pa.array(frac_diffs, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume", "zscore_20", "frac_diff_0.4"],
    )
    return FeatureMatrix(table)


class FlawedOutOfBoundsStrategy(AbstractStrategy):
    """Flawed strategy returning weight 2.5 outside [-1.0, 1.0]."""

    def __init__(self) -> None:
        super().__init__(name="FlawedOutOfBounds")

    def compute_weights(self, feature_matrix: FeatureMatrix) -> pa.Array:
        n = feature_matrix.num_rows
        return pa.array([2.5] * n, type=pa.float64())  # Invalid out of bounds!


class TestStrategySDK:
    """Test suite for Strategy SDK algorithms and SignalDataFrame validation."""

    def test_mean_reversion_strategy_signals(self, sample_feature_matrix: FeatureMatrix) -> None:
        """Verify MeanReversionStrategy generates correct target weights."""
        strategy = MeanReversionStrategy(zscore_col="zscore_20", entry_threshold=2.0)
        signal_df = strategy.generate_signals(sample_feature_matrix)

        assert isinstance(signal_df, SignalDataFrame)
        assert signal_df.num_rows == 10

        weights = signal_df.table["weight"].to_numpy()
        # zscores: [NaN, 0.0, -2.5, 2.5, 0.0, -3.0, 3.0, 0.5, -0.5, 0.0]
        # weights: [0.0, 0.0, +1.0, -1.0, 0.0, +1.0, -1.0, 0.0,  0.0, 0.0]
        assert weights[0] == 0.0
        assert weights[2] == 1.0  # Oversold -> Long
        assert weights[3] == -1.0  # Overbought -> Short

    def test_trend_following_strategy_signals(self, sample_feature_matrix: FeatureMatrix) -> None:
        """Verify TrendFollowingStrategy signal directions."""
        strategy = TrendFollowingStrategy(feature_col="frac_diff_0.4")
        signal_df = strategy.generate_signals(sample_feature_matrix)

        weights = signal_df.table["weight"].to_numpy()
        # frac_diffs: [NaN, -0.5, -0.1, 0.2, 0.5, 0.1, -0.2, -0.3, 0.4, 0.0]
        assert weights[0] == 0.0
        assert weights[1] == -1.0
        assert weights[3] == 1.0

    def test_out_of_bounds_weights_raises_strategy_execution_error(self, sample_feature_matrix: FeatureMatrix) -> None:
        """Verify StrategyExecutionError when weight exceeds [-1.0, 1.0]."""
        strategy = FlawedOutOfBoundsStrategy()
        with pytest.raises(StrategyExecutionError) as exc_info:
            strategy.generate_signals(sample_feature_matrix)

        assert "out of bounds" in str(exc_info.value)

    def test_missing_feature_column_raises_strategy_execution_error(self, sample_feature_matrix: FeatureMatrix) -> None:
        """Verify StrategyExecutionError when required feature column is missing."""
        strategy = MeanReversionStrategy(zscore_col="nonexistent_zscore")
        with pytest.raises(StrategyExecutionError) as exc_info:
            strategy.generate_signals(sample_feature_matrix)

        assert "not found in FeatureMatrix" in str(exc_info.value)
