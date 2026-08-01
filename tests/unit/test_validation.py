"""Unit tests for ATHENA v2 statistical validation engine (athena.validation)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import InsufficientDataError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.features import FractionalDiffTransformer, RollingZScoreTransformer
from athena.models.research import ValidationResult
from athena.simulation import LinearSlippageModel, SimulationResult
from athena.strategy import MeanReversionStrategy
from athena.validation import (
    CombinatorialPurgedCV,
    CPCVResult,
    CPCVSplitter,
    CPCVValidator,
    StatisticalValidator,
    calculate_dsr,
    calculate_psr,
)


@pytest.fixture
def mock_simulation_result() -> SimulationResult:
    """Fixture producing a mock SimulationResult with 100 periods of equity data."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100

    np.random.seed(42)
    equity_curve = 100000.0 * np.exp(np.cumsum(np.random.normal(0.001, 0.01, 100)))

    equity_table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(equity_curve, type=pa.float64()),
            pa.array(equity_curve - 100000.0, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "equity", "pnl"],
    )

    trade_table = pa.Table.from_batches([], schema=pa.schema([("trade_id", pa.string())]))
    position_table = pa.Table.from_batches([], schema=pa.schema([("position_units", pa.float64())]))

    return SimulationResult(
        equity_table=equity_table,
        trade_table=trade_table,
        position_table=position_table,
        initial_capital=100000.0,
    )


@pytest.fixture
def sample_ohlcv_table() -> pa.Table:
    """Fixture generating 10,000 rows of synthetic OHLCV market data."""
    n = 10000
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


class TestStatisticalValidation:
    """Test suite for PSR, DSR calculations, StatisticalValidator, and CPCV."""

    def test_calculate_psr_success_and_insufficient_data(self) -> None:
        """Verify calculate_psr returns valid probability and enforces sample size."""
        np.random.seed(42)
        returns = np.random.normal(0.005, 0.01, 50)
        psr = calculate_psr(returns, benchmark_sharpe=0.0)

        assert 0.0 <= psr <= 1.0
        assert psr > 0.5

        with pytest.raises(InsufficientDataError):
            calculate_psr(returns[:15])

    def test_calculate_dsr_deflation(self) -> None:
        """Verify DSR decreases as trial count N increases (correcting p-hacking)."""
        np.random.seed(42)
        returns = np.random.normal(0.002, 0.01, 50)

        dsr_single = calculate_dsr(returns, trials_count=1)
        dsr_multi = calculate_dsr(returns, trials_count=100)

        assert dsr_multi < dsr_single

    def test_statistical_validator_evaluate(self, mock_simulation_result: SimulationResult) -> None:
        """Verify StatisticalValidator evaluates simulation output into ValidationResult."""
        validator = StatisticalValidator(benchmark_sharpe=0.0, confidence_level=0.95)
        val_result = validator.evaluate(mock_simulation_result, trials_count=1)

        assert isinstance(val_result, ValidationResult)
        assert 0.0 <= val_result.probabilistic_sharpe_ratio <= 1.0
        assert 0.0 <= val_result.deflated_sharpe_ratio <= 1.0

    def test_legacy_combinatorial_purged_cv_split(self) -> None:
        """Verify legacy CombinatorialPurgedCV split generation."""
        cpcv = CombinatorialPurgedCV(n_splits=5, purge_window=5, embargo_window=5)
        splits = cpcv.split(num_samples=100)

        assert len(splits) == 5
        for split in splits:
            assert len(split.test_indices) > 0
            assert len(split.train_indices) > 0
            overlap = np.intersect1d(split.test_indices, split.train_indices)
            assert len(overlap) == 0

    def test_cpcv_splitter_combination_math(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify CPCVSplitter C(5, 2) = 10 combination split generation."""
        splitter = CPCVSplitter(n_splits=5, k_test_folds=2, purge_window=10, embargo_window=10)
        splits = splitter.generate_splits(sample_ohlcv_table)

        assert len(splits) == 10  # C(5, 2) = 10

        for split in splits:
            assert len(split.test_fold_indices) == 2
            # Train and Test indices must be strictly disjoint
            overlap = np.intersect1d(split.train_indices, split.test_indices)
            assert len(overlap) == 0

    def test_cpcv_validator_end_to_end_evaluate(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify end-to-end CPCVValidator out-of-sample backtest and path reconstruction."""
        validator = CPCVValidator(n_splits=5, k_test_folds=2, purge_window=10, embargo_window=10)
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

        assert isinstance(result, CPCVResult)
        assert result.n_splits == 5
        assert result.k_test_folds == 2
        assert result.num_combinations == 10
        assert result.num_paths == 4  # C(4, 1) = 4 paths for N=5, k=2
        assert len(result.path_results) == 4
        assert "median_sharpe_ratio" in result.to_dict()
