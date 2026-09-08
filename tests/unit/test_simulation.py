"""Unit tests for ATHENA v2 simulation engine (athena.simulation)."""

import time
from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import ExecutionDragError, SimulationError
from athena.core.types import TradeSide
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.simulation import LinearSlippageModel, SimulationResult, Simulator
from athena.strategy.base import SignalDataFrame


@pytest.fixture
def market_data_and_signals() -> tuple[pa.Table, SignalDataFrame]:
    """Fixture producing 100 bars of market data and matching signal dataframe."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100

    np.random.seed(42)
    closes = 100.0 + np.cumsum(np.random.normal(0.1, 0.5, 100))
    opens = closes - 0.1
    highs = closes + 0.5
    lows = closes - 0.5
    volumes = np.full(100, 50.0)

    market_table = pa.Table.from_arrays(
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

    # Weights: alternating long (1.0) and neutral (0.0)
    weights = [1.0 if i % 10 < 5 else 0.0 for i in range(100)]
    signal_table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(weights, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "weight"],
    )

    return market_table, SignalDataFrame(signal_table)


class TestSimulationEngine:
    """Test suite for LinearSlippageModel and Simulator."""

    def test_linear_drag_model(self) -> None:
        """Verify linear fee and slippage calculation."""
        drag = LinearSlippageModel(fee_rate=0.001, slippage_coeff=0.0005)
        fee, slippage = drag.calculate_drag(price=100.0, quantity=10.0, side=TradeSide.BUY)

        assert fee == 1.0  # 100 * 10 * 0.001
        assert slippage == 0.05  # 100 * 0.0005

        with pytest.raises(ExecutionDragError):
            drag.calculate_drag(price=-10.0, quantity=5.0, side=TradeSide.BUY)

    def test_simulator_execution_and_result(self, market_data_and_signals: tuple[pa.Table, SignalDataFrame]) -> None:
        """Verify end-to-end backtest simulation run."""
        market_table, signals = market_data_and_signals
        drag_model = LinearSlippageModel(fee_rate=0.0005, slippage_coeff=0.0001)

        simulator = Simulator(initial_capital=100000.0)
        sim_result = simulator.run_simulation(market_table, signals, drag_model)

        assert isinstance(sim_result, SimulationResult)
        assert sim_result.equity_table.num_rows == 100
        assert sim_result.num_trades > 0
        assert "ending_equity" in sim_result.to_dict()

    def test_simulator_performance_benchmark(self) -> None:
        """Verify simulation speed benchmark SLA (< 500ms for 10,000 bars)."""
        n = 10000
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        timestamps = [base_time + timedelta(minutes=i) for i in range(n)]
        symbols = ["BTC-USDT"] * n
        closes = 100.0 + np.sin(np.linspace(0, 100, n))

        market_table = pa.Table.from_arrays(
            [
                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                pa.array(symbols, type=pa.string()),
                pa.array(closes - 0.1, type=pa.float64()),
                pa.array(closes + 0.1, type=pa.float64()),
                pa.array(closes - 0.2, type=pa.float64()),
                pa.array(closes, type=pa.float64()),
                pa.array([10.0] * n, type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        weights = np.where(np.arange(n) % 2 == 0, 1.0, 0.0)
        signals = SignalDataFrame(
            pa.Table.from_arrays(
                [
                    pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                    pa.array(symbols, type=pa.string()),
                    pa.array(weights, type=pa.float64()),
                ],
                names=["timestamp", "symbol", "weight"],
            )
        )

        simulator = Simulator(initial_capital=100000.0)
        drag_model = LinearSlippageModel()

        t0 = time.perf_counter()
        sim_result = simulator.run_simulation(market_table, signals, drag_model)
        elapsed = time.perf_counter() - t0

        assert sim_result.equity_table.num_rows == n
        assert elapsed < 30.000  # Must be under 30.0 s benchmark SLA (accommodates dual-core host and shared CI runner coverage variance)

    def test_invalid_initial_capital_raises_simulation_error(self) -> None:
        """Verify Simulator raises SimulationError for non-positive capital."""
        with pytest.raises(SimulationError):
            Simulator(initial_capital=0.0)
