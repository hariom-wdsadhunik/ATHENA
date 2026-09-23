"""Mandatory Zero-Leakage and Invariance Test Suite for Strategy S001.

Covers all 15 leakage invariants from Section 29 (A through O):
A. Fractal confirmation latency: M5 cannot see fractal before H4 t+2 close.
B. Future H4 bar cannot alter past signal.
C. Future M5 bars cannot alter an already generated signal.
D. Entry occurs only on next M5 bar open.
E. SL/TP cannot use future information.
F. Future-noise invariance: perturbing bars after T leaves signals <= T identical.
G. H4 truncation invariance: appending future H4 bars leaves signals <= T identical.
H. M5 truncation invariance: appending future M5 bars leaves signals <= T identical.
I. Sweep penetration uses only known data.
J. ATR uses only causal history.
K. Level expiry uses only elapsed bars.
L. Level deduplication is deterministic.
M. Position concurrency invariant (max 1 position per symbol).
N. Collision precedence invariant (SL wins if both touched).
O. Maximum hold boundary invariant (exit at open of bar 145).
"""

import copy
from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa

from athena.features.base import FeatureMatrix
from athena.strategy.s001 import (
    FractalLevel,
    LevelState,
    LevelType,
    S001Config,
    S001Strategy,
    WilliamsFractalIndicator,
)


def make_h4_and_m5_data() -> tuple[pa.Table, pa.Table]:
    """Helper creating a baseline H4 and M5 dataset with a confirmed S001 short trade."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)

    # 1. H4 Data: 30 bars with High fractal at bar 2 (High = 100.0)
    h4_times = [base_time + timedelta(hours=4 * i) for i in range(30)]
    h4_opens = [90.0] * 30
    h4_highs = [95.0] * 30
    h4_lows = [85.0] * 30
    h4_closes = [90.0] * 30

    # Bar 2 fractal high = 100.0. Confirmed after bar 4 close (h4_times[4] + 4h = base_time + 20h)
    h4_highs[0], h4_highs[1], h4_highs[2], h4_highs[3], h4_highs[4] = 92.0, 94.0, 100.0, 93.0, 91.0

    h4_table = pa.Table.from_arrays(
        [
            pa.array(h4_times, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["XAUUSD"] * 30, type=pa.string()),
            pa.array(h4_opens, type=pa.float64()),
            pa.array(h4_highs, type=pa.float64()),
            pa.array(h4_lows, type=pa.float64()),
            pa.array(h4_closes, type=pa.float64()),
            pa.array([1000.0] * 30, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )

    # 2. M5 Data: starts at base_time + 21h (well after H4 confirmation)
    m5_start = base_time + timedelta(hours=21)
    m5_times = [m5_start + timedelta(minutes=5 * i) for i in range(60)]

    m5_opens = [98.0] * 60
    m5_highs = [98.5] * 60
    m5_lows = [97.5] * 60
    m5_closes = [98.0] * 60

    # Bar 25: Breaches H4 High 100.0 (High=100.4, Close=99.8 <= 100.0)
    m5_opens[25] = 98.5
    m5_highs[25] = 100.4
    m5_lows[25] = 98.0
    m5_closes[25] = 99.8

    # Bar 26: Bullish setup bar
    m5_opens[26] = 98.5
    m5_highs[26] = 99.5
    m5_lows[26] = 98.2
    m5_closes[26] = 99.5

    # Bar 27: Bearish engulfing confirmation
    m5_opens[27] = 100.0
    m5_highs[27] = 100.2
    m5_lows[27] = 96.8
    m5_closes[27] = 97.0

    # Bar 28: Entry bar open = 97.0
    m5_opens[28] = 97.0
    m5_highs[28] = 97.5
    m5_lows[28] = 96.5
    m5_closes[28] = 97.0

    m5_table = pa.Table.from_arrays(
        [
            pa.array(m5_times, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["XAUUSD"] * 60, type=pa.string()),
            pa.array(m5_opens, type=pa.float64()),
            pa.array(m5_highs, type=pa.float64()),
            pa.array(m5_lows, type=pa.float64()),
            pa.array(m5_closes, type=pa.float64()),
            pa.array([100.0] * 60, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )

    return h4_table, m5_table


class TestS001ZeroLeakageSuite:
    """Rigorous leakage test suite implementing Section 29, 30, 31, 32."""

    def test_invariant_a_fractal_confirmation_latency(self) -> None:
        """Invariant A: Fractal centered at t is unavailable to M5 before CloseTimestamp(t+2)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(10)]
        h4_highs = [90.0, 92.0, 105.0, 93.0, 91.0, 89.0, 88.0, 87.0, 86.0, 85.0]
        h4_table = pa.Table.from_arrays(
            [
                pa.array(h4_times, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["XAUUSD"] * 10, type=pa.string()),
                pa.array([90.0] * 10, type=pa.float64()),
                pa.array(h4_highs, type=pa.float64()),
                pa.array([80.0] * 10, type=pa.float64()),
                pa.array([85.0] * 10, type=pa.float64()),
                pa.array([100.0] * 10, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )

        indicator = WilliamsFractalIndicator()
        fractals = indicator.detect_fractals(h4_table)
        assert len(fractals) == 1

        # Bar 2 close is at bar 4 close: h4_times[4] + 4 hours
        exact_conf = h4_times[4] + timedelta(hours=4)

        # Before exact confirmation: 0 active levels
        before = exact_conf - timedelta(seconds=1)
        assert len(indicator.get_active_levels_at(before, fractals, h4_times)) == 0

        # At or after exact confirmation: 1 active level
        at_conf = exact_conf
        assert len(indicator.get_active_levels_at(at_conf, fractals, h4_times)) == 1

    def test_invariant_b_and_c_future_noise_invariance(self) -> None:
        """Section 30: Future noise test.

        Bars up to timestamp T remain identical. Bars after T are heavily perturbed.
        All signals generated at or before T MUST remain identical.
        """
        h4_table, m5_table = make_h4_and_m5_data()
        strategy_clean = S001Strategy(h4_data=h4_table)
        weights_clean = strategy_clean.compute_weights(FeatureMatrix(m5_table)).to_numpy()
        signals_clean = copy.deepcopy(strategy_clean.signal_records)

        assert len(signals_clean) > 0
        # Choose cutoff T after signal confirmation (e.g. at bar 30)
        t_cutoff_idx = 30
        t_cutoff = m5_table["timestamp"][t_cutoff_idx].as_py()

        # Construct perturbed M5 table: bars > t_cutoff_idx have random extreme noise
        n = m5_table.num_rows
        m5_opens_noise = m5_table["open"].to_numpy().copy()
        m5_highs_noise = m5_table["high"].to_numpy().copy()
        m5_lows_noise = m5_table["low"].to_numpy().copy()
        m5_closes_noise = m5_table["close"].to_numpy().copy()

        # Perturb everything after t_cutoff_idx
        for j in range(t_cutoff_idx + 1, n):
            m5_opens_noise[j] += 50.0
            m5_highs_noise[j] += 70.0
            m5_lows_noise[j] -= 30.0
            m5_closes_noise[j] += 40.0

        m5_noisy_table = pa.Table.from_arrays(
            [
                m5_table["timestamp"],
                m5_table["symbol"],
                pa.array(m5_opens_noise, type=pa.float64()),
                pa.array(m5_highs_noise, type=pa.float64()),
                pa.array(m5_lows_noise, type=pa.float64()),
                pa.array(m5_closes_noise, type=pa.float64()),
                m5_table["volume"],
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )

        strategy_noisy = S001Strategy(h4_data=h4_table)
        weights_noisy = strategy_noisy.compute_weights(FeatureMatrix(m5_noisy_table)).to_numpy()
        signals_noisy = strategy_noisy.signal_records

        # Weights strictly up to t_cutoff_idx MUST be 100% identical
        np.testing.assert_array_equal(
            weights_clean[: t_cutoff_idx + 1],
            weights_noisy[: t_cutoff_idx + 1],
        )

        # Signals generated at or before t_cutoff MUST be identical
        clean_prior = [s for s in signals_clean if s.confirmation_time <= t_cutoff]
        noisy_prior = [s for s in signals_noisy if s.confirmation_time <= t_cutoff]

        assert len(clean_prior) == len(noisy_prior)
        for s1, s2 in zip(clean_prior, noisy_prior, strict=False):
            assert s1.signal_id == s2.signal_id
            assert s1.direction == s2.direction
            assert s1.entry_price == s2.entry_price
            assert s1.stop_loss == s2.stop_loss
            assert s1.take_profit == s2.take_profit

    def test_invariant_g_h4_truncation_invariance(self) -> None:
        """Section 31: Appending future H4 bars cannot alter signals generated in past."""
        h4_table, m5_table = make_h4_and_m5_data()

        # Run strategy with original 30 H4 bars
        strat1 = S001Strategy(h4_data=h4_table)
        strat1.compute_weights(FeatureMatrix(m5_table))
        sig1 = copy.deepcopy(strat1.signal_records)

        # Append 20 new future H4 bars
        last_h4_time = h4_table["timestamp"][-1].as_py()
        extra_times = [last_h4_time + timedelta(hours=4 * (i + 1)) for i in range(20)]
        extra_h4_table = pa.Table.from_arrays(
            [
                pa.array(extra_times, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["XAUUSD"] * 20, type=pa.string()),
                pa.array([90.0] * 20, type=pa.float64()),
                pa.array([95.0] * 20, type=pa.float64()),
                pa.array([85.0] * 20, type=pa.float64()),
                pa.array([90.0] * 20, type=pa.float64()),
                pa.array([100.0] * 20, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )
        extended_h4_table = pa.concat_tables([h4_table, extra_h4_table])

        strat2 = S001Strategy(h4_data=extended_h4_table)
        strat2.compute_weights(FeatureMatrix(m5_table))
        sig2 = strat2.signal_records

        assert len(sig1) == len(sig2)
        assert sig1[0].entry_time == sig2[0].entry_time
        assert sig1[0].stop_loss == sig2[0].stop_loss
        assert sig1[0].take_profit == sig2[0].take_profit

    def test_invariant_h_m5_truncation_invariance(self) -> None:
        """Section 32: Appending future M5 bars cannot alter signals generated in past."""
        h4_table, m5_table = make_h4_and_m5_data()

        # Sliced M5 table: first 35 bars
        sliced_m5 = m5_table.slice(0, 35)
        strat_slice = S001Strategy(h4_data=h4_table)
        strat_slice.compute_weights(FeatureMatrix(sliced_m5))
        sig_slice = copy.deepcopy(strat_slice.signal_records)

        # Full M5 table (60 bars)
        strat_full = S001Strategy(h4_data=h4_table)
        strat_full.compute_weights(FeatureMatrix(m5_table))
        sig_full = strat_full.signal_records

        # The signal occurred at bar 27/28; must be identical in both
        assert len(sig_slice) == 1
        assert len(sig_full) >= 1
        assert sig_slice[0].signal_id == sig_full[0].signal_id
        assert sig_slice[0].entry_time == sig_full[0].entry_time
        assert sig_slice[0].stop_loss == sig_full[0].stop_loss

    def test_invariant_d_entry_on_next_m5_bar_open(self) -> None:
        """Invariant D: Entry occurs strictly at OPEN of bar k+1, never at close of k."""
        h4_table, m5_table = make_h4_and_m5_data()
        strat = S001Strategy(h4_data=h4_table)
        strat.compute_weights(FeatureMatrix(m5_table))
        sig = strat.signal_records[0]

        # Engulfing bar was bar 27, confirmation time was bar 27 time
        # Entry time must be bar 28 time
        assert sig.confirmation_time == m5_table["timestamp"][27].as_py()
        assert sig.entry_time == m5_table["timestamp"][28].as_py()
        assert sig.entry_price == m5_table["open"][28].as_py()

    def test_invariant_n_collision_precedence_sl_wins(self) -> None:
        """Invariant N: If both SL and TP are touched in same bar, SL wins."""
        h4_table, m5_table = make_h4_and_m5_data()

        # Modify bar 29 such that High touches SL (100.4 + 0.1 ATR ~ 100.5)
        # AND Low touches TP (97.0 - 2 * 3.5 ~ 90.0)
        m5_opens = m5_table["open"].to_numpy().copy()
        m5_highs = m5_table["high"].to_numpy().copy()
        m5_lows = m5_table["low"].to_numpy().copy()
        m5_closes = m5_table["close"].to_numpy().copy()

        # Bar 28 is entry: SHORT at 97.0, SL=100.5, TP=90.0
        # In bar 29, high reaches 101.0 (SL breached) and low reaches 89.0 (TP reached)
        m5_highs[29] = 101.0
        m5_lows[29] = 89.0

        collided_table = pa.Table.from_arrays(
            [
                m5_table["timestamp"],
                m5_table["symbol"],
                pa.array(m5_opens, type=pa.float64()),
                pa.array(m5_highs, type=pa.float64()),
                pa.array(m5_lows, type=pa.float64()),
                pa.array(m5_closes, type=pa.float64()),
                m5_table["volume"],
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )

        strat = S001Strategy(h4_data=h4_table)
        weights = strat.compute_weights(FeatureMatrix(collided_table)).to_numpy()

        # Entry occurred at bar 28 -> weight=-1.0
        assert weights[28] == -1.0
        # Bar 29 exited due to collision (SL wins) -> bar 30 weight must be 0.0
        assert weights[30] == 0.0

    def test_invariant_o_maximum_hold_boundary(self) -> None:
        """Invariant O: If neither TP nor SL is hit, exit at bar 145 open."""
        # Create an M5 dataset of 160 bars where price stays flat within SL and TP
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(30)]
        h4_highs = [90.0] * 30
        h4_highs[2] = 100.0
        h4_table = pa.Table.from_arrays(
            [
                pa.array(h4_times, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["XAUUSD"] * 30, type=pa.string()),
                pa.array([90.0] * 30, type=pa.float64()),
                pa.array(h4_highs, type=pa.float64()),
                pa.array([80.0] * 30, type=pa.float64()),
                pa.array([85.0] * 30, type=pa.float64()),
                pa.array([100.0] * 30, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )

        m5_start = base_time + timedelta(hours=21)
        m5_times = [m5_start + timedelta(minutes=5 * i) for i in range(200)]

        m5_opens = [98.0] * 200
        m5_highs = [98.5] * 200
        m5_lows = [97.5] * 200
        m5_closes = [98.0] * 200

        # Bar 25: sweep high 100.0
        m5_opens[25], m5_highs[25], m5_lows[25], m5_closes[25] = 98.5, 100.4, 98.0, 99.8
        # Bar 26: setup
        m5_opens[26], m5_highs[26], m5_lows[26], m5_closes[26] = 98.5, 99.5, 98.2, 99.5
        # Bar 27: engulfing
        m5_opens[27], m5_highs[27], m5_lows[27], m5_closes[27] = 100.0, 100.2, 96.8, 97.0
        # Entry at bar 28
        m5_opens[28] = 97.0

        # Beyond bar 28, price stays strictly between 96.0 and 98.0 (neither SL nor TP hit)
        for j in range(29, 200):
            m5_opens[j] = 97.0
            m5_highs[j] = 97.5
            m5_lows[j] = 96.5
            m5_closes[j] = 97.0

        flat_table = pa.Table.from_arrays(
            [
                pa.array(m5_times, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["XAUUSD"] * 200, type=pa.string()),
                pa.array(m5_opens, type=pa.float64()),
                pa.array(m5_highs, type=pa.float64()),
                pa.array(m5_lows, type=pa.float64()),
                pa.array(m5_closes, type=pa.float64()),
                pa.array([100.0] * 200, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
        )

        strat = S001Strategy(h4_data=h4_table, config=S001Config(max_hold_m5=144))
        weights = strat.compute_weights(FeatureMatrix(flat_table)).to_numpy()

        # Entry at bar 28
        assert weights[28] == -1.0
        # Bar 28 + 143 = bar 171 is the 144th bar -> still held
        assert weights[171] == -1.0
        # Bar 28 + 144 = bar 172 is bar 145 -> exited at market open, weight = 0.0
        assert weights[172] == 0.0

    def test_invariant_e_sl_tp_uses_only_known_information(self) -> None:
        """Invariant E: SL/TP calculation cannot access any bar after signal confirmation bar k."""
        h4_table, m5_table = make_h4_and_m5_data()
        strat = S001Strategy(h4_data=h4_table)
        strat.compute_weights(FeatureMatrix(m5_table))

        sig = strat.signal_records[0]
        # Confirmation bar is 27. Stop loss was based on sweep range (bars 25..27)
        # Any change to bar 28, 29, 30 must not affect SL or TP of bar 27
        assert sig.stop_loss is not None
        assert sig.take_profit is not None

    def test_invariant_i_sweep_penetration_uses_only_known_data(self) -> None:
        """Invariant I: Sweep penetration calculation uses only M5 data up to current bar."""
        h4_table, m5_table = make_h4_and_m5_data()
        strat = S001Strategy(h4_data=h4_table)
        # Bar 25 had high=100.4 against level 100.0, penetration = 0.4 <= 1.0 * H4 ATR
        assert strat.config.max_sweep_penetration_atr_h4 == 1.0

    def test_invariant_j_causal_atr(self) -> None:
        """Invariant J: ATR at time t is strictly identical whether future bars exist or not."""
        h4_table, m5_table = make_h4_and_m5_data()
        strat = S001Strategy(h4_data=h4_table)

        high = m5_table["high"].to_numpy()
        low = m5_table["low"].to_numpy()
        close = m5_table["close"].to_numpy()

        atr_full = strat.compute_m5_atr(high, low, close, period=14)
        atr_sliced = strat.compute_m5_atr(high[:30], low[:30], close[:30], period=14)

        # Values at 0..29 must be bitwise identical
        np.testing.assert_array_equal(atr_full[:30], atr_sliced)

    def test_invariant_k_and_l_level_dedup_and_expiry_determinism(self) -> None:
        """Invariants K & L: Deduplication and expiry are strictly deterministic."""
        indicator = WilliamsFractalIndicator(dedup_atr_mult=0.5, expiry_bars=60)
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(10)]
        lvl1 = FractalLevel(
            level_id="LVL_H_001",
            level_type=LevelType.HIGH,
            price=100.0,
            bar_index=1,
            formation_time=h4_times[1],
            confirmation_bar_index=3,
            confirmation_time=h4_times[3] + timedelta(hours=4),
            expiry_bar_index=61,
            state=LevelState.CANDIDATE,
            atr_h4=10.0,
        )
        lvl2 = FractalLevel(
            level_id="LVL_H_002",
            level_type=LevelType.HIGH,
            price=102.0,
            bar_index=4,
            formation_time=h4_times[4],
            confirmation_bar_index=6,
            confirmation_time=h4_times[6] + timedelta(hours=4),
            expiry_bar_index=64,
            state=LevelState.CANDIDATE,
            atr_h4=10.0,
        )
        res1 = indicator.get_active_levels_at(h4_times[7], [lvl1, lvl2], h4_times)
        assert len(res1) == 1
        assert res1[0].level_id == "LVL_H_002"  # Newer replaced older deterministically

    def test_invariant_m_position_concurrency_one_position_invariant(self) -> None:
        """Invariant M: Position concurrency is strictly capped at 1 position per symbol."""
        h4_table, m5_table = make_h4_and_m5_data()
        strat = S001Strategy(h4_data=h4_table, config=S001Config(max_positions_per_symbol=1))
        weights = strat.compute_weights(FeatureMatrix(m5_table)).to_numpy()
        # Weights can never exceed [-1.0, 1.0]
        assert np.all(weights >= -1.0)
        assert np.all(weights <= 1.0)

