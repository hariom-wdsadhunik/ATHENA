"""Unit tests for ATHENA v2 Walk Forward Validation Engine (athena.validation.walk_forward)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import InsufficientDataError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.features import FractionalDiffTransformer, RollingZScoreTransformer
from athena.simulation import LinearSlippageModel
from athena.strategy import MeanReversionStrategy
from athena.validation import (
    WalkForwardResult,
    WalkForwardValidator,
    WalkForwardWindowType,
)


@pytest.fixture
def sample_ohlcv_table() -> pa.Table:
    """Fixture generating 15,000 rows of synthetic OHLCV market data."""
    n = 15000
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(n)]
    symbols = ["BTC-USDT"] * n

    np.random.seed(42)
    price_changes = np.random.normal(0, 0.5, n)
    closes = 100.0 + np.cumsum(price_changes)
    opens = closes - 0.2
    highs = closes + 0.5
    lows = closes - 0.5
    volumes = np.random.uniform(10.0, 100.0, n)

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


class TestWalkForwardValidator:
    """Test suite for WalkForwardValidator split generation, temporal safety, and multi-fold evaluation."""

    def test_rolling_window_split_generation(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify rolling window walk-forward split generation."""
        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ROLLING,
            train_window_size=5000,
            test_window_size=2500,
            step_size=2500,
        )
        splits = validator.generate_splits(sample_ohlcv_table)

        # 15,000 bars total: 5000 train + 2500 test = 7500 for fold 0;
        # Fold 0: Test [5000:7500], Train [0:5000]
        # Fold 1: Test [7500:10000], Train [2500:7500]
        # Fold 2: Test [10000:12500], Train [5000:10000]
        # Fold 3: Test [12500:15000], Train [7500:12500]
        assert len(splits) == 4

        f0 = splits[0]
        assert f0.fold_index == 0
        assert f0.train_start == 0
        assert f0.train_end == 5000
        assert f0.test_start == 5000
        assert f0.test_end == 7500

        f1 = splits[1]
        assert f1.fold_index == 1
        assert f1.train_start == 2500
        assert f1.train_end == 7500
        assert f1.test_start == 7500
        assert f1.test_end == 10000

    def test_anchored_expanding_window_split_generation(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify anchored/expanding window walk-forward split generation."""
        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ANCHORED,
            train_window_size=5000,
            test_window_size=2500,
            step_size=2500,
        )
        splits = validator.generate_splits(sample_ohlcv_table)

        assert len(splits) == 4

        # Fold 0 train_start=0, Fold 1 train_start=0 (anchored at t=0)
        assert splits[0].train_start == 0
        assert splits[1].train_start == 0
        assert splits[1].train_end == 7500  # Train window expands
        assert splits[1].test_start == 7500

    def test_temporal_isolation_invariant(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify that max(train_index) < min(test_index) for every generated fold."""
        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ROLLING,
            train_window_size=4000,
            test_window_size=2000,
            step_size=2000,
            purge_window=10,
        )
        splits = validator.generate_splits(sample_ohlcv_table)

        for split in splits:
            assert split.train_end <= split.test_start - 10
            assert split.train_end < split.test_start

    def test_insufficient_data_raises_exception(self) -> None:
        """Verify InsufficientDataError when table row count is less than minimum required."""
        small_table = pa.Table.from_arrays(
            [pa.array([100.0] * 100)],
            names=["close"],
        )
        validator = WalkForwardValidator(train_window_size=500, test_window_size=100)

        with pytest.raises(InsufficientDataError):
            validator.generate_splits(small_table)

    def test_invalid_parameters_raise_value_error(self) -> None:
        """Verify ValueError on invalid configuration parameters."""
        with pytest.raises(ValueError, match="train_window_size must be > 0"):
            WalkForwardValidator(train_window_size=0)

        with pytest.raises(ValueError, match="test_window_size must be > 0"):
            WalkForwardValidator(test_window_size=-5)

        with pytest.raises(ValueError, match="step_size must be > 0"):
            WalkForwardValidator(step_size=0)

    def test_end_to_end_walk_forward_evaluation(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify end-to-end multi-fold walk-forward backtest evaluation."""
        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ROLLING,
            train_window_size=5000,
            test_window_size=2500,
            step_size=2500,
        )
        transformers = [
            FractionalDiffTransformer(d=0.4, lookback_window=10),
            RollingZScoreTransformer(window=20),
        ]
        strategy = MeanReversionStrategy(zscore_col="zscore_20", entry_threshold=1.5)
        drag_model = LinearSlippageModel(fee_rate=0.0002, slippage_coeff=0.0001)

        result = validator.evaluate(
            table=sample_ohlcv_table,
            transformers=transformers,
            strategy=strategy,
            drag_model=drag_model,
            initial_capital=100000.0,
        )

        assert isinstance(result, WalkForwardResult)
        assert result.num_folds == 4
        assert len(result.fold_results) == 4
        assert result.aggregated_oos_equity.num_rows == 10000  # 4 folds x 2500 test rows
        assert "overall_sharpe_ratio" in result.to_dict()
        assert isinstance(result.overall_sharpe_ratio, float)
