"""Unit tests for ATHENA v2 Monte Carlo Validation Engine (athena.validation.monte_carlo)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import InsufficientDataError
from athena.simulation.result import SimulationResult
from athena.validation import (
    MonteCarloResampler,
    MonteCarloResamplingMethod,
    MonteCarloResult,
    MonteCarloValidator,
)


@pytest.fixture
def mock_simulation_result() -> SimulationResult:
    """Fixture producing a mock SimulationResult with 500 periods of equity data."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(500)]
    symbols = ["BTC-USDT"] * 500

    np.random.seed(42)
    equity_curve = 100000.0 * np.exp(np.cumsum(np.random.normal(0.001, 0.01, 500)))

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


class TestMonteCarloValidator:
    """Test suite for MonteCarloResampler algorithms and MonteCarloValidator evaluation."""

    def test_resampler_trade_shuffle(self) -> None:
        """Verify trade_shuffle permutes elements preserving length and set composition."""
        rng = np.random.default_rng(42)
        original = np.array([1.0, -0.5, 2.0, -1.0, 0.5])
        shuffled = MonteCarloResampler.trade_shuffle(original, rng)

        assert len(shuffled) == len(original)
        assert set(shuffled) == set(original)

    def test_resampler_bootstrap(self) -> None:
        """Verify i.i.d. bootstrap samples elements with replacement."""
        rng = np.random.default_rng(42)
        original = np.array([1.0, -0.5, 2.0, -1.0, 0.5, 1.5, -0.2])
        bootstrapped = MonteCarloResampler.bootstrap(original, rng)

        assert len(bootstrapped) == len(original)

    def test_resampler_stationary_bootstrap(self) -> None:
        """Verify stationary bootstrap with geometric block lengths preserves array size."""
        rng = np.random.default_rng(42)
        original = np.random.normal(0.001, 0.01, 100)
        resampled = MonteCarloResampler.stationary_bootstrap(original, block_length=10, rng=rng)

        assert len(resampled) == len(original)

    def test_monte_carlo_validator_end_to_end_evaluate(self, mock_simulation_result: SimulationResult) -> None:
        """Verify MonteCarloValidator end-to-end evaluation produces complete MonteCarloResult."""
        validator = MonteCarloValidator(
            iterations=100,
            resampling_method=MonteCarloResamplingMethod.BOOTSTRAP,
            random_seed=42,
            confidence_level=0.95,
        )

        result = validator.evaluate(mock_simulation_result)

        assert isinstance(result, MonteCarloResult)
        assert result.iterations == 100
        assert len(result.return_distribution) == 100
        assert len(result.max_drawdown_distribution) == 100
        assert len(result.sharpe_distribution) == 100
        assert result.p5_return <= result.median_return <= result.p95_return
        assert result.worst_case_return <= result.best_case_return
        assert 0.0 <= result.probability_of_loss <= 1.0
        assert 0.0 <= result.probability_exceeding_target <= 1.0
        assert "mean_return" in result.to_dict()

    def test_insufficient_data_raises_exception(self) -> None:
        """Verify InsufficientDataError when sample count is less than 5."""
        validator = MonteCarloValidator(iterations=50)
        short_returns = np.array([0.01, -0.01, 0.02])

        with pytest.raises(InsufficientDataError):
            validator.evaluate(short_returns)

    def test_invalid_parameters_raise_value_error(self) -> None:
        """Verify ValueError on invalid configuration parameters."""
        with pytest.raises(ValueError, match="iterations must be > 0"):
            MonteCarloValidator(iterations=0)

        with pytest.raises(ValueError, match="block_length must be > 0"):
            MonteCarloValidator(block_length=-2)

        with pytest.raises(ValueError, match="confidence_level must be in"):
            MonteCarloValidator(confidence_level=0.2)
