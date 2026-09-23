"""Unit tests for S001 mathematical equivalence and execution drag models.

Verifies:
1. FixedSpreadLinearDragModel & XAUUSDExecutionDragModel:
   - Native point/pip spread ($0.25/oz) invariance across gold price regimes ($1,200 vs $1,800).
   - Linear slippage (0.00005) and commission (0.00003) scaling.
   - Entry/exit cost accounting and Simulator trade reconciliation (Gross PnL - Drag == Net PnL).
2. S001 Strategy Mathematical Equivalence across 5 slices:
   - Slice 1: Early 2016 conditions (base ~1335.0)
   - Slice 2: Middle B0 2019 conditions (base ~1450.0)
   - Slice 3: Late 2022 conditions (base ~1800.0)
   - Slice 4: H4 boundary transition edge cases
   - Slice 5: Weekend / market closure gap boundaries
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import ExecutionDragError
from athena.core.types import TradeSide
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.features.base import FeatureMatrix
from athena.simulation import (
    FixedSpreadLinearDragModel,
    Simulator,
    XAUUSDExecutionDragModel,
)
from athena.strategy.base import SignalDataFrame
from athena.strategy.s001 import (
    LevelState,
    S001Config,
    S001SignalRecord,
    S001Strategy,
    SignalDirection,
    SweepSetup,
)

# ============================================================================
# PART 1: FixedSpreadLinearDragModel Unit & Reconciliation Tests
# ============================================================================


class TestFixedSpreadLinearDragModel:
    """Test suite for FixedSpreadLinearDragModel."""

    def test_initialization_and_validation(self) -> None:
        """Verify parameter bounds checking on initialization."""
        model = FixedSpreadLinearDragModel(spread=0.25, slippage_coeff=0.00005, fee_rate=0.00003)
        assert model.spread == 0.25
        assert model.half_spread == 0.125
        assert model.slippage_coeff == 0.00005
        assert model.fee_rate == 0.00003

        with pytest.raises(ExecutionDragError, match="Spread, slippage coefficient, and fee rate"):
            FixedSpreadLinearDragModel(spread=-0.01)

        with pytest.raises(ExecutionDragError, match="Spread, slippage coefficient, and fee rate"):
            FixedSpreadLinearDragModel(slippage_coeff=-0.0001)

        with pytest.raises(ExecutionDragError, match="Spread, slippage coefficient, and fee rate"):
            FixedSpreadLinearDragModel(fee_rate=-0.0001)

    def test_invalid_price_and_quantity_raise_error(self) -> None:
        """Verify invalid price or quantity raises ExecutionDragError."""
        model = FixedSpreadLinearDragModel()
        with pytest.raises(ExecutionDragError, match="Invalid price"):
            model.calculate_drag(price=-10.0, quantity=1.0, side=TradeSide.BUY)
        with pytest.raises(ExecutionDragError, match="Invalid price"):
            model.calculate_drag(price=1000.0, quantity=0.0, side=TradeSide.BUY)

    def test_spread_invariance_across_gold_prices(self) -> None:
        """Verify native $0.25/oz spread round-trip is strictly invariant to gold price level.

        At $1,200/oz vs $1,800/oz:
        - Spread drag per leg is exactly $0.125 ($0.25 round-trip).
        - Slippage drag scales with price: $1200 * 0.00005 = $0.06 vs $1800 * 0.00005 = $0.09.
        - Commission scales with notional: $1200 * 0.00003 = $0.036 vs $1800 * 0.00003 = $0.054.
        """
        model = FixedSpreadLinearDragModel(spread=0.25, slippage_coeff=0.00005, fee_rate=0.00003)

        # Gold at $1,200 / oz, 1 unit
        fee_1200, slip_1200 = model.calculate_drag(price=1200.0, quantity=1.0, side=TradeSide.BUY)
        assert fee_1200 == pytest.approx(1200.0 * 1.0 * 0.00003, rel=1e-7)
        # Slippage includes half-spread (0.125) + price slippage (1200 * 0.00005 = 0.06) = 0.185
        assert slip_1200 == pytest.approx(0.125 + 0.060, rel=1e-7)

        # Gold at $1,800 / oz, 1 unit
        fee_1800, slip_1800 = model.calculate_drag(price=1800.0, quantity=1.0, side=TradeSide.BUY)
        assert fee_1800 == pytest.approx(1800.0 * 1.0 * 0.00003, rel=1e-7)
        # Slippage includes half-spread (0.125) + price slippage (1800 * 0.00005 = 0.09) = 0.215
        assert slip_1800 == pytest.approx(0.125 + 0.090, rel=1e-7)

        # The spread portion alone in both regimes is exactly 0.125 per leg (0.25 round trip)
        spread_component_1200 = slip_1200 - (1200.0 * 0.00005)
        spread_component_1800 = slip_1800 - (1800.0 * 0.00005)
        assert spread_component_1200 == pytest.approx(0.125, rel=1e-7)
        assert spread_component_1800 == pytest.approx(0.125, rel=1e-7)
        assert (spread_component_1200 * 2.0) == pytest.approx(0.25, rel=1e-7)
        assert (spread_component_1800 * 2.0) == pytest.approx(0.25, rel=1e-7)

    def test_entry_and_exit_side_cost_breakdowns(self) -> None:
        """Verify BUY and SELL legs calculate drag consistently."""
        model = FixedSpreadLinearDragModel(spread=0.25, slippage_coeff=0.00005, fee_rate=0.00003)
        price = 1500.0
        qty = 2.0

        fee_buy, slip_buy = model.calculate_drag(price, qty, TradeSide.BUY)
        fee_sell, slip_sell = model.calculate_drag(price, qty, TradeSide.SELL)

        assert fee_buy == fee_sell == pytest.approx(1500.0 * 2.0 * 0.00003, rel=1e-7)
        assert slip_buy == slip_sell == pytest.approx(0.125 + (1500.0 * 0.00005), rel=1e-7)

    def test_round_trip_reconciliation_in_simulator(self) -> None:
        """Verify complete round-trip trade reconciliation: gross_pnl - total_drag == net_pnl."""
        # 3 bars: bar 0 = flat, bar 1 = enter long, bar 2 = exit
        timestamps = [
            datetime(2025, 1, 1, 10, 0, tzinfo=UTC),
            datetime(2025, 1, 1, 10, 5, tzinfo=UTC),
            datetime(2025, 1, 1, 10, 10, tzinfo=UTC),
        ]
        opens = [1500.0, 1500.0, 1600.0]
        highs = [1505.0, 1510.0, 1605.0]
        lows = [1495.0, 1495.0, 1595.0]
        closes = [1500.0, 1500.0, 1600.0]
        volumes = [100.0] * 3

        market_table = pa.Table.from_arrays(
            [
                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["XAUUSD"] * 3, type=pa.string()),
                pa.array(opens, type=pa.float64()),
                pa.array(highs, type=pa.float64()),
                pa.array(lows, type=pa.float64()),
                pa.array(closes, type=pa.float64()),
                pa.array(volumes, type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        # Signals: Enter long at bar 1 (close=1500), exit at bar 2 (close=1600)
        weights = [0.0, 1.0, 0.0]
        signals = SignalDataFrame(
            pa.Table.from_arrays(
                [
                    pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                    pa.array(["XAUUSD"] * 3, type=pa.string()),
                    pa.array(weights, type=pa.float64()),
                ],
                names=["timestamp", "symbol", "weight"],
            )
        )

        initial_capital = 100_000.0
        drag_model = FixedSpreadLinearDragModel(spread=0.25, slippage_coeff=0.00005, fee_rate=0.00003)
        simulator = Simulator(initial_capital=initial_capital)
        result = simulator.run_simulation(market_table, signals, drag_model)

        assert result.num_trades == 2
        trade_tbl = result.trade_table
        sides = trade_tbl["side"].to_pylist()
        prices = trade_tbl["price"].to_pylist()
        quantities = trade_tbl["quantity"].to_pylist()
        fees = trade_tbl["fee"].to_pylist()
        slips = trade_tbl["slippage"].to_pylist()

        assert sides[0] == TradeSide.BUY.value
        assert sides[1] == TradeSide.SELL.value

        # Entry analysis
        p_in_nominal = closes[1]  # 1500.0
        q_in = quantities[0]
        expected_slip_in = 0.125 + (p_in_nominal * 0.00005)
        expected_p_in_exec = p_in_nominal + expected_slip_in
        expected_fee_in = p_in_nominal * q_in * 0.00003

        assert slips[0] == pytest.approx(expected_slip_in, rel=1e-7)
        assert prices[0] == pytest.approx(expected_p_in_exec, rel=1e-7)
        assert fees[0] == pytest.approx(expected_fee_in, rel=1e-7)

        # Exit analysis
        p_out_nominal = closes[2]  # 1600.0
        q_out = quantities[1]
        assert q_in == pytest.approx(q_out, rel=1e-7)
        expected_slip_out = 0.125 + (p_out_nominal * 0.00005)
        expected_p_out_exec = p_out_nominal - expected_slip_out
        expected_fee_out = p_out_nominal * q_out * 0.00003

        assert slips[1] == pytest.approx(expected_slip_out, rel=1e-7)
        assert prices[1] == pytest.approx(expected_p_out_exec, rel=1e-7)
        assert fees[1] == pytest.approx(expected_fee_out, rel=1e-7)

        # PnL reconciliation
        gross_pnl = (p_out_nominal - p_in_nominal) * q_in
        total_fees = fees[0] + fees[1]
        total_slippage = (expected_slip_in + expected_slip_out) * q_in
        total_drag = total_fees + total_slippage
        net_pnl = gross_pnl - total_drag

        ending_equity = result.equity_table["equity"].to_pylist()[-1]
        actual_net_pnl = ending_equity - initial_capital

        assert actual_net_pnl == pytest.approx(net_pnl, rel=1e-7)
        assert gross_pnl - total_drag == pytest.approx(actual_net_pnl, rel=1e-7)

    def test_xauusd_execution_drag_model_alias(self) -> None:
        """Verify alias XAUUSDExecutionDragModel points directly to FixedSpreadLinearDragModel."""
        assert XAUUSDExecutionDragModel is FixedSpreadLinearDragModel
        model = XAUUSDExecutionDragModel()
        assert isinstance(model, FixedSpreadLinearDragModel)
        assert model.spread == 0.25


# ============================================================================
# PART 2: S001 Reference Unoptimized Implementation (Faithful to Commit 4b1ca52)
# ============================================================================


class ReferenceUnoptimizedS001Strategy(S001Strategy):
    """Reference implementation that faithfully retains unoptimized linear scans from commit 4b1ca52."""

    def compute_weights(  # type: ignore[override]
        self,
        feature_matrix: FeatureMatrix,
    ) -> pa.Array:
        """Compute signal weights using original unoptimized linear scanning on every M5 bar."""
        table = feature_matrix.table
        symbol = str(table["symbol"][0].as_py())
        n = table.num_rows

        h4_table = self._resolve_h4_table(symbol)
        if h4_table is None:
            return pa.array(np.zeros(n, dtype=np.float64), type=pa.float64())

        m5_times = table["timestamp"].to_pylist()
        m5_open = np.asarray(table["open"].to_numpy(), dtype=np.float64)
        m5_high = np.asarray(table["high"].to_numpy(), dtype=np.float64)
        m5_low = np.asarray(table["low"].to_numpy(), dtype=np.float64)
        m5_close = np.asarray(table["close"].to_numpy(), dtype=np.float64)

        # Compute causal M5 ATR14
        m5_atr = self.compute_m5_atr(m5_high, m5_low, m5_close, period=14)

        # Precompute all raw fractals from H4
        h4_times: list[datetime] = h4_table["timestamp"].to_pylist()
        all_fractals = self.fractal_indicator.detect_fractals(h4_table)

        weights = np.zeros(n, dtype=np.float64)
        self.signal_records.clear()

        # State tracking
        active_setups: list[SweepSetup] = []
        open_position: dict[str, Any] | None = None
        pending_entry: S001SignalRecord | None = None
        current_weight = 0.0

        for i in range(n):
            current_time = m5_times[i]

            # 1. Manage existing open position (if any)
            if open_position is not None:
                pos_entry_bar = open_position["entry_bar"]
                pos_dir = open_position["direction"]
                sl = open_position["sl"]
                tp = open_position["tp"]
                bars_held = i - pos_entry_bar + 1

                if bars_held > self.config.max_hold_m5:
                    current_weight = 0.0
                    open_position["exit_reason"] = "MAX_HOLD_EXPIRED"
                    open_position["exit_bar"] = i
                    open_position["exit_price"] = m5_open[i]
                    open_position = None
                else:
                    sl_hit = False
                    tp_hit = False

                    if pos_dir == SignalDirection.LONG:
                        if m5_low[i] <= sl:
                            sl_hit = True
                        if m5_high[i] >= tp:
                            tp_hit = True
                    else:  # SHORT
                        if m5_high[i] >= sl:
                            sl_hit = True
                        if m5_low[i] <= tp:
                            tp_hit = True

                    if sl_hit and tp_hit:
                        current_weight = 0.0
                        open_position["exit_reason"] = "COLLISION_SL_PRECEDENCE"
                        open_position["exit_bar"] = i
                        open_position["exit_price"] = sl
                        open_position = None
                    elif sl_hit:
                        current_weight = 0.0
                        open_position["exit_reason"] = "STOP_LOSS"
                        open_position["exit_bar"] = i
                        open_position["exit_price"] = sl
                        open_position = None
                    elif tp_hit:
                        current_weight = 0.0
                        open_position["exit_reason"] = "TAKE_PROFIT"
                        open_position["exit_bar"] = i
                        open_position["exit_price"] = tp
                        open_position = None

            # 2. Check pending signal entry for bar i (open of k+1)
            if pending_entry is not None:
                if open_position is None and self.config.max_positions_per_symbol >= 1:
                    open_position = {
                        "signal": pending_entry,
                        "entry_bar": i,
                        "entry_price": m5_open[i],
                        "direction": pending_entry.direction,
                        "sl": pending_entry.stop_loss,
                        "tp": pending_entry.take_profit,
                    }
                    current_weight = 1.0 if pending_entry.direction == SignalDirection.LONG else -1.0
                pending_entry = None

            # Apply current position weight to bar i
            weights[i] = current_weight

            # 3. ATR warm-up gate
            if i < 1 or np.isnan(m5_atr[i]) or m5_atr[i] <= 0.0:
                continue

            # 4. UNOPTIMIZED: Linear scan of active H4 levels as of current M5 bar
            active_levels = self.fractal_indicator.get_active_levels_at(
                current_time=current_time,
                all_fractals=all_fractals,
                h4_timestamps=h4_times,
            )

            # Check for new sweeps initiated by bar i
            for lvl in active_levels:
                new_setup = self.sweep_detector.check_initial_sweep(
                    level=lvl,
                    bar_idx=i,
                    bar_time=current_time,
                    high=float(m5_high[i]),
                    low=float(m5_low[i]),
                    close=float(m5_close[i]),
                )
                if new_setup is not None:
                    active_setups.append(new_setup)

            # 5. Update and evaluate existing active setups
            surviving_setups: list[SweepSetup] = []

            for setup in active_setups:
                if setup.sweep_bar_index != i:
                    valid = self.sweep_detector.update_setup(
                        setup=setup,
                        bar_idx=i,
                        bar_time=current_time,
                        high=float(m5_high[i]),
                        low=float(m5_low[i]),
                        close=float(m5_close[i]),
                    )
                    if not valid:
                        continue

                # Check if setup has returned inside
                if setup.returned_inside:
                    prev_o = float(m5_open[i - 1])
                    prev_c = float(m5_close[i - 1])
                    curr_o = float(m5_open[i])
                    curr_c = float(m5_close[i])

                    engulfing_confirmed = self.engulfing_detector.check_engulfing(
                        direction=setup.direction,
                        prev_open=prev_o,
                        prev_close=prev_c,
                        curr_open=curr_o,
                        curr_close=curr_c,
                    )

                    if engulfing_confirmed:
                        sweep_slice_high = m5_high[setup.sweep_bar_index : i + 1]
                        sweep_slice_low = m5_low[setup.sweep_bar_index : i + 1]
                        curr_atr = float(m5_atr[i])
                        buffer_dist = self.config.sl_buffer_atr_m5 * curr_atr

                        expected_entry = float(m5_open[i + 1]) if i + 1 < n else float(m5_close[i])

                        if setup.direction == SignalDirection.LONG:
                            sweep_min_low = float(np.min(sweep_slice_low))
                            sl = sweep_min_low - buffer_dist
                            stop_dist = expected_entry - sl
                            tp = expected_entry + (self.config.risk_reward * stop_dist)
                        else:  # SHORT
                            sweep_max_high = float(np.max(sweep_slice_high))
                            sl = sweep_max_high + buffer_dist
                            stop_dist = sl - expected_entry
                            tp = expected_entry - (self.config.risk_reward * stop_dist)

                        min_stop_req = self.config.minimum_stop_atr_m5 * curr_atr
                        if stop_dist > min_stop_req and stop_dist > 0.0:
                            sig_id = f"SIG_{setup.setup_id}_{i}"
                            record = S001SignalRecord(
                                signal_id=sig_id,
                                symbol=symbol,
                                timeframe="5m",
                                level_id=setup.level.level_id,
                                direction=setup.direction,
                                sweep_time=setup.sweep_time,
                                confirmation_time=current_time,
                                entry_time=m5_times[i + 1] if i + 1 < n else current_time,
                                entry_price=expected_entry,
                                stop_loss=sl,
                                take_profit=tp,
                                risk_reward=self.config.risk_reward,
                                stop_distance=stop_dist,
                                atr_m5=curr_atr,
                                reason="SWEEP_ENGULFING_CONFIRMED",
                                metadata={"sweep_bars": i - setup.sweep_bar_index + 1},
                            )
                            self.signal_records.append(record)

                            setup.level.state = LevelState.MITIGATED

                            if open_position is None:
                                pending_entry = record

                            continue
                        else:
                            setup.is_invalidated = True
                            setup.invalidation_reason = "MIN_STOP_DISTANCE_FAILED"
                            continue

                surviving_setups.append(setup)

            active_setups = surviving_setups

        return pa.array(weights, type=pa.float64())


# ============================================================================
# PART 3: Data Slice Generator
# ============================================================================


def generate_synthetic_slice(
    start_time: datetime,
    num_h4_bars: int = 15,
    base_price: float = 1335.0,
    seed: int = 42,
    include_weekend_gap: bool = False,
) -> tuple[pa.Table, pa.Table]:
    """Generate aligned H4 and M5 synthetic datasets with deterministic fractal and sweep setups."""
    rng = np.random.default_rng(seed)

    # 1. Generate H4 data
    h4_timestamps: list[datetime] = []
    current_dt = start_time
    for _ in range(num_h4_bars):
        if include_weekend_gap and current_dt.weekday() == 4 and current_dt.hour >= 20:
            # Jump from Friday 20:00 to Sunday 20:00 (48-hour gap)
            current_dt += timedelta(days=2)
        h4_timestamps.append(current_dt)
        current_dt += timedelta(hours=4)

    h4_opens: list[float] = []
    h4_highs: list[float] = []
    h4_lows: list[float] = []
    h4_closes: list[float] = []

    price = base_price
    for idx in range(num_h4_bars):
        # Create an artificial prominent peak at index 3 to guarantee an H4 high fractal
        if idx == 3:
            h = price + 25.0
            low_p = price - 5.0
            o = price + 2.0
            c = price + 15.0
        # Create an artificial prominent trough at index 8 to guarantee an H4 low fractal
        elif idx == 8:
            h = price + 5.0
            low_p = price - 25.0
            o = price - 2.0
            c = price - 15.0
        else:
            ret = rng.normal(0.0, 3.0)
            o = price
            c = price + ret
            h = max(o, c) + abs(rng.normal(2.0, 1.0))
            low_p = min(o, c) - abs(rng.normal(2.0, 1.0))
            price = c

        h4_opens.append(o)
        h4_highs.append(h)
        h4_lows.append(low_p)
        h4_closes.append(c)

    h4_table = pa.Table.from_arrays(
        [
            pa.array(h4_timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["XAUUSD"] * num_h4_bars, type=pa.string()),
            pa.array(h4_opens, type=pa.float64()),
            pa.array(h4_highs, type=pa.float64()),
            pa.array(h4_lows, type=pa.float64()),
            pa.array(h4_closes, type=pa.float64()),
            pa.array([500.0] * num_h4_bars, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )

    # 2. Generate M5 data matching the H4 intervals
    m5_timestamps: list[datetime] = []
    m5_opens: list[float] = []
    m5_highs: list[float] = []
    m5_lows: list[float] = []
    m5_closes: list[float] = []

    for h4_idx, h4_ts in enumerate(h4_timestamps):
        h4_open_p = h4_opens[h4_idx]

        m5_p = h4_open_p
        for m in range(48):  # 48 M5 bars per 4H bar
            bar_t = h4_ts + timedelta(minutes=m * 5)
            m5_timestamps.append(bar_t)

            # In later H4 bars (e.g. index 6 or 11), engineer sweeps of the earlier fractals
            if h4_idx == 6 and m == 10:
                # Sweep the high fractal formed at h4 idx 3
                target_sweep = h4_highs[3] + 1.0
                o = target_sweep - 2.0
                h = target_sweep + 0.5
                low_p = o - 1.0
                c = target_sweep - 1.5  # Return inside!
            elif h4_idx == 6 and m == 11:
                # Engulfing bearish confirmation
                o = m5_closes[-1]
                h = o + 0.5
                low_p = o - 8.0
                c = o - 7.5  # Large bearish engulfing
            else:
                o = m5_p
                ret = rng.normal(0.0, 0.5)
                c = o + ret
                h = max(o, c) + abs(rng.normal(0.4, 0.2))
                low_p = min(o, c) - abs(rng.normal(0.4, 0.2))

            m5_opens.append(o)
            m5_highs.append(h)
            m5_lows.append(low_p)
            m5_closes.append(c)
            m5_p = c

    num_m5 = len(m5_timestamps)
    m5_table = pa.Table.from_arrays(
        [
            pa.array(m5_timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["XAUUSD"] * num_m5, type=pa.string()),
            pa.array(m5_opens, type=pa.float64()),
            pa.array(m5_highs, type=pa.float64()),
            pa.array(m5_lows, type=pa.float64()),
            pa.array(m5_closes, type=pa.float64()),
            pa.array([50.0] * num_m5, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )

    return h4_table, m5_table


# ============================================================================
# PART 4: Equivalence Verification across 5 Required Slices
# ============================================================================


class TestS001MathematicalEquivalence:
    """Rigorous mathematical equivalence suite comparing optimized vs reference S001."""

    def _verify_equivalence(self, h4_table: pa.Table, m5_table: pa.Table) -> None:
        """Run both implementations and assert 100% bitwise identity."""
        config = S001Config()
        ref_strategy = ReferenceUnoptimizedS001Strategy(config=config, h4_data=h4_table)
        opt_strategy = S001Strategy(config=config, h4_data=h4_table)

        # 1. Run reference unoptimized algorithm
        ref_features = FeatureMatrix(m5_table)
        ref_weights = ref_strategy.compute_weights(ref_features).to_numpy()
        ref_signals = list(ref_strategy.signal_records)

        # 2. Run optimized strategy
        opt_features = FeatureMatrix(m5_table)
        opt_weights = opt_strategy.compute_weights(opt_features).to_numpy()
        opt_signals = list(opt_strategy.signal_records)

        # Assert identical signal count
        assert len(opt_signals) == len(ref_signals), (
            f"Signal count mismatch: opt={len(opt_signals)} vs ref={len(ref_signals)}"
        )

        # Assert exact signal field identity
        for opt_sig, ref_sig in zip(opt_signals, ref_signals, strict=True):
            assert opt_sig.signal_id == ref_sig.signal_id
            assert opt_sig.symbol == ref_sig.symbol
            assert opt_sig.timeframe == ref_sig.timeframe
            assert opt_sig.level_id == ref_sig.level_id
            assert opt_sig.direction == ref_sig.direction
            assert opt_sig.sweep_time == ref_sig.sweep_time
            assert opt_sig.confirmation_time == ref_sig.confirmation_time
            assert opt_sig.entry_time == ref_sig.entry_time
            assert opt_sig.entry_price == pytest.approx(ref_sig.entry_price, abs=1e-10)
            assert opt_sig.stop_loss == pytest.approx(ref_sig.stop_loss, abs=1e-10)
            assert opt_sig.take_profit == pytest.approx(ref_sig.take_profit, abs=1e-10)
            assert opt_sig.atr_m5 == pytest.approx(ref_sig.atr_m5, abs=1e-10)
            assert opt_sig.stop_distance == pytest.approx(ref_sig.stop_distance, abs=1e-10)
            assert opt_sig.risk_reward == pytest.approx(ref_sig.risk_reward, abs=1e-10)
            assert opt_sig.reason == ref_sig.reason
            assert opt_sig.metadata == ref_sig.metadata

        # Assert identical weight arrays
        np.testing.assert_array_equal(opt_weights, ref_weights)

    def test_equivalence_slice_1_early_2016(self) -> None:
        """Slice 1: Early 2016 market conditions (base price ~1335.0)."""
        h4_tbl, m5_tbl = generate_synthetic_slice(
            start_time=datetime(2016, 8, 8, 0, 0, tzinfo=UTC),
            num_h4_bars=16,
            base_price=1335.0,
            seed=101,
        )
        self._verify_equivalence(h4_tbl, m5_tbl)

    def test_equivalence_slice_2_middle_b0_2019(self) -> None:
        """Slice 2: Middle B0 2019 market conditions (base price ~1450.0)."""
        h4_tbl, m5_tbl = generate_synthetic_slice(
            start_time=datetime(2019, 6, 3, 0, 0, tzinfo=UTC),
            num_h4_bars=16,
            base_price=1450.0,
            seed=202,
        )
        self._verify_equivalence(h4_tbl, m5_tbl)

    def test_equivalence_slice_3_late_2022(self) -> None:
        """Slice 3: Late 2022 market conditions (base price ~1800.0)."""
        h4_tbl, m5_tbl = generate_synthetic_slice(
            start_time=datetime(2022, 10, 3, 0, 0, tzinfo=UTC),
            num_h4_bars=16,
            base_price=1800.0,
            seed=303,
        )
        self._verify_equivalence(h4_tbl, m5_tbl)

    def test_equivalence_slice_4_h4_boundary_edge_cases(self) -> None:
        """Slice 4: H4 boundary transitions (00:00, 04:00, 08:00, etc.).

        Verifies that newly confirmed fractals (which confirm 2 H4 bars after peak)
        and expiring levels become active / inactive at the exact identical M5 boundary bar.
        """
        h4_tbl, m5_tbl = generate_synthetic_slice(
            start_time=datetime(2020, 1, 6, 0, 0, tzinfo=UTC),
            num_h4_bars=20,
            base_price=1550.0,
            seed=404,
        )
        self._verify_equivalence(h4_tbl, m5_tbl)

    def test_equivalence_slice_5_weekend_market_closures(self) -> None:
        """Slice 5: Friday close (21:00 UTC) to Sunday open (21:00 UTC) gap.

        Verifies that incremental H4 advancement properly advances across multi-bar
        weekend gaps without skipping levels or producing state divergence.
        """
        h4_tbl, m5_tbl = generate_synthetic_slice(
            start_time=datetime(2021, 5, 21, 8, 0, tzinfo=UTC),
            num_h4_bars=18,
            base_price=1850.0,
            seed=505,
            include_weekend_gap=True,
        )
        self._verify_equivalence(h4_tbl, m5_tbl)
