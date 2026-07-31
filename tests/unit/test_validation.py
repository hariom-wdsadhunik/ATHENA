"""Unit tests for ATHENA v2 statistical validation engine (athena.validation)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import InsufficientDataError
from athena.models.research import ValidationResult
from athena.simulation.result import SimulationResult
from athena.validation import (
    CombinatorialPurgedCV,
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
    # Positive drift returns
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


class TestStatisticalValidation:
    """Test suite for PSR, DSR calculations, StatisticalValidator, and CPCV."""

    def test_calculate_psr_success_and_insufficient_data(self) -> None:
        """Verify calculate_psr returns valid probability and enforces sample size."""
        np.random.seed(42)
        returns = np.random.normal(0.005, 0.01, 50)
        psr = calculate_psr(returns, benchmark_sharpe=0.0)

        assert 0.0 <= psr <= 1.0
        assert psr > 0.5  # Positive drift should exceed 50%

        # Insufficient data (< 30)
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
        assert len(val_result.metrics) == 5

    def test_combinatorial_purged_cv_split(self) -> None:
        """Verify CPCV split generation with purging and embargoing."""
        cpcv = CombinatorialPurgedCV(n_splits=5, purge_window=5, embargo_window=5)
        splits = cpcv.split(num_samples=100)

        assert len(splits) == 5
        for split in splits:
            assert len(split.test_indices) > 0
            assert len(split.train_indices) > 0
            # Test indices and Train indices must be disjoint
            overlap = np.intersect1d(split.test_indices, split.train_indices)
            assert len(overlap) == 0
