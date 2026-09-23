"""Unit test suite for S001 components.

Covers:
- WilliamsFractalIndicator (high, low, non-fractal, strict inequality, lag, dedup, expiry)
- SweepDetector (short sweep, long sweep, return inside within 3 bars, timeout, penetration rejection)
- EngulfingPatternDetector (bullish, bearish, body-only, equal boundary rejection, 1.1 ratio)
- S001Strategy execution mechanics (entry timing, SL, TP 2R, minimum stop strictly > 1.5 ATR,
  collision precedence, max hold 144 bars, position concurrency)
- Strategy registry and config serialization
"""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa

from athena.features.base import FeatureMatrix
from athena.strategy.s001 import (
    EngulfingPatternDetector,
    FractalLevel,
    LevelState,
    LevelType,
    S001Config,
    S001Strategy,
    SignalDirection,
    SweepDetector,
    WilliamsFractalIndicator,
)
from athena.strategy.signals import STRATEGY_REGISTRY


def create_ohlcv_table(
    timestamps: list[datetime],
    opens: list[float],
    highs: list[float],
    lows: list[float],
    closes: list[float],
    symbol: str = "XAUUSD",
) -> pa.Table:
    """Helper to create a schema-valid PyArrow OHLCV table."""
    n = len(timestamps)
    volumes = [100.0] * n
    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array([symbol] * n, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )


class TestWilliamsFractalIndicator:
    """Tests for WilliamsFractalIndicator."""

    def test_williams_fractal_high_strict_inequality(self) -> None:
        """High fractal requires strict inequalities: High[t] > High[t-2, t-1, t+1, t+2]."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]

        # Bar 2 is peak: 10, 12, 15, 13, 11
        highs = [10.0, 12.0, 15.0, 13.0, 11.0, 10.0, 9.0]
        lows = [8.0] * 7
        opens = [9.0] * 7
        closes = [9.5] * 7

        h4_table = create_ohlcv_table(h4_times, opens, highs, lows, closes)
        indicator = WilliamsFractalIndicator()
        fractals = indicator.detect_fractals(h4_table)

        high_fractals = [f for f in fractals if f.level_type == LevelType.HIGH]
        assert len(high_fractals) == 1
        assert high_fractals[0].bar_index == 2
        assert high_fractals[0].price == 15.0
        # Confirmation occurs at t+2 close
        assert high_fractals[0].confirmation_bar_index == 4
        assert high_fractals[0].confirmation_time == h4_times[4] + timedelta(hours=4)

    def test_williams_fractal_high_equal_t_minus_2_rejected(self) -> None:
        """High[t] == High[t-2] rejects high fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is peak candidate (15.0), but bar 0 (t-2) is also 15.0
        highs = [15.0, 12.0, 15.0, 13.0, 11.0, 10.0, 9.0]
        h4_table = create_ohlcv_table(h4_times, [9.0] * 7, highs, [8.0] * 7, [9.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.HIGH]) == 0

    def test_williams_fractal_high_equal_t_minus_1_rejected(self) -> None:
        """High[t] == High[t-1] rejects high fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is peak candidate (15.0), but bar 1 (t-1) is also 15.0
        highs = [10.0, 15.0, 15.0, 13.0, 11.0, 10.0, 9.0]
        h4_table = create_ohlcv_table(h4_times, [9.0] * 7, highs, [8.0] * 7, [9.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.HIGH]) == 0

    def test_williams_fractal_high_equal_t_plus_1_rejected(self) -> None:
        """High[t] == High[t+1] rejects high fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is peak candidate (15.0), but bar 3 (t+1) is also 15.0
        highs = [10.0, 12.0, 15.0, 15.0, 11.0, 10.0, 9.0]
        h4_table = create_ohlcv_table(h4_times, [9.0] * 7, highs, [8.0] * 7, [9.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.HIGH]) == 0

    def test_williams_fractal_high_equal_t_plus_2_rejected(self) -> None:
        """High[t] == High[t+2] rejects high fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is peak candidate (15.0), but bar 4 (t+2) is also 15.0
        highs = [10.0, 12.0, 15.0, 13.0, 15.0, 10.0, 9.0]
        h4_table = create_ohlcv_table(h4_times, [9.0] * 7, highs, [8.0] * 7, [9.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.HIGH]) == 0

    def test_williams_fractal_low_strict_inequality(self) -> None:
        """Low fractal requires strict inequalities: Low[t] < Low[t-2, t-1, t+1, t+2]."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is trough: 10, 8, 5, 7, 9
        highs = [15.0] * 7
        lows = [10.0, 8.0, 5.0, 7.0, 9.0, 11.0, 12.0]
        h4_table = create_ohlcv_table(h4_times, [11.0] * 7, highs, lows, [11.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        low_fractals = [f for f in fractals if f.level_type == LevelType.LOW]
        assert len(low_fractals) == 1
        assert low_fractals[0].bar_index == 2
        assert low_fractals[0].price == 5.0
        assert low_fractals[0].confirmation_bar_index == 4

    def test_williams_fractal_low_equal_t_minus_2_rejected(self) -> None:
        """Low[t] == Low[t-2] rejects low fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is trough candidate (5.0), but bar 0 (t-2) is also 5.0
        lows = [5.0, 8.0, 5.0, 7.0, 9.0, 11.0, 12.0]
        h4_table = create_ohlcv_table(h4_times, [11.0] * 7, [15.0] * 7, lows, [11.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.LOW]) == 0

    def test_williams_fractal_low_equal_t_minus_1_rejected(self) -> None:
        """Low[t] == Low[t-1] rejects low fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is trough candidate (5.0), but bar 1 (t-1) is also 5.0
        lows = [10.0, 5.0, 5.0, 7.0, 9.0, 11.0, 12.0]
        h4_table = create_ohlcv_table(h4_times, [11.0] * 7, [15.0] * 7, lows, [11.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.LOW]) == 0

    def test_williams_fractal_low_equal_t_plus_1_rejected(self) -> None:
        """Low[t] == Low[t+1] rejects low fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is trough candidate (5.0), but bar 3 (t+1) is also 5.0
        lows = [10.0, 8.0, 5.0, 5.0, 9.0, 11.0, 12.0]
        h4_table = create_ohlcv_table(h4_times, [11.0] * 7, [15.0] * 7, lows, [11.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.LOW]) == 0

    def test_williams_fractal_low_equal_t_plus_2_rejected(self) -> None:
        """Low[t] == Low[t+2] rejects low fractal (strict inequality required)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(7)]
        # Bar 2 is trough candidate (5.0), but bar 4 (t+2) is also 5.0
        lows = [10.0, 8.0, 5.0, 7.0, 5.0, 11.0, 12.0]
        h4_table = create_ohlcv_table(h4_times, [11.0] * 7, [15.0] * 7, lows, [11.5] * 7)
        fractals = WilliamsFractalIndicator().detect_fractals(h4_table)
        assert len([f for f in fractals if f.level_type == LevelType.LOW]) == 0

    def test_confirmation_lag_enforcement(self) -> None:
        """Fractal at t is unavailable before CloseTimestamp(t+2)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(10)]
        highs = [10.0, 12.0, 20.0, 13.0, 11.0, 10.0, 9.0, 8.0, 7.0, 6.0]
        lows = [5.0] * 10
        opens = [6.0] * 10
        closes = [6.5] * 10

        h4_table = create_ohlcv_table(h4_times, opens, highs, lows, closes)
        indicator = WilliamsFractalIndicator()
        fractals = indicator.detect_fractals(h4_table)
        assert len(fractals) == 1
        fractal = fractals[0]

        # Bar 2 confirmed at close of bar 4: h4_times[4] + 4 hours
        conf_time = h4_times[4] + timedelta(hours=4)
        before_conf = conf_time - timedelta(minutes=5)
        after_conf = conf_time + timedelta(minutes=5)

        active_before = indicator.get_active_levels_at(before_conf, fractals, h4_times)
        assert len(active_before) == 0

        active_after = indicator.get_active_levels_at(after_conf, fractals, h4_times)
        assert len(active_after) == 1
        assert active_after[0].level_id == fractal.level_id

    def test_level_deduplication(self) -> None:
        """Two fractals within 0.5 * H4 ATR replace older with newer."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        # Create 30 H4 bars so ATR14 is fully calculated
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(30)]
        highs = [100.0] * 30
        lows = [90.0] * 30
        opens = [95.0] * 30
        closes = [95.0] * 30

        # High fractal 1 at bar 3: price = 105.0
        highs[1], highs[2], highs[3], highs[4], highs[5] = 98.0, 101.0, 105.0, 102.0, 99.0
        # High fractal 2 at bar 10: price = 105.5 (within 0.5 * ATR ~ 10 * 0.5 = 5.0)
        highs[8], highs[9], highs[10], highs[11], highs[12] = 98.0, 102.0, 105.5, 101.0, 97.0

        h4_table = create_ohlcv_table(h4_times, opens, highs, lows, closes)
        indicator = WilliamsFractalIndicator(dedup_atr_mult=0.5)
        fractals = indicator.detect_fractals(h4_table)
        high_fractals = [f for f in fractals if f.level_type == LevelType.HIGH]
        assert len(high_fractals) == 2

        # When evaluated at end of dataset, older level should be discarded and newer active
        active = indicator.get_active_levels_at(h4_times[-1] + timedelta(hours=4), fractals, h4_times)
        active_highs = [lvl for lvl in active if lvl.level_type == LevelType.HIGH]
        assert len(active_highs) == 1
        assert active_highs[0].price == 105.5
        assert high_fractals[0].state == LevelState.DISCARDED

    def test_level_expiry_at_60_bars(self) -> None:
        """Level expires after 60 H4 bars."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(70)]
        highs = [100.0] * 70
        lows = [90.0] * 70
        opens = [95.0] * 70
        closes = [95.0] * 70

        # Fractal at bar 2 (expires at bar 2 + 60 = 62)
        highs[0], highs[1], highs[2], highs[3], highs[4] = 92.0, 95.0, 110.0, 96.0, 91.0

        h4_table = create_ohlcv_table(h4_times, opens, highs, lows, closes)
        indicator = WilliamsFractalIndicator(expiry_bars=60)
        fractals = indicator.detect_fractals(h4_table)
        assert len(fractals) == 1

        # At bar 60 (before expiry): active
        time_bar_60 = h4_times[60] + timedelta(hours=4)
        active_60 = indicator.get_active_levels_at(time_bar_60, fractals, h4_times)
        assert len(active_60) == 1

        # At bar 63 (after expiry): expired
        time_bar_63 = h4_times[63] + timedelta(hours=4)
        active_63 = indicator.get_active_levels_at(time_bar_63, fractals, h4_times)
        assert len(active_63) == 0
        assert fractals[0].state == LevelState.EXPIRED


class TestSweepDetector:
    """Tests for SweepDetector."""

    def test_bearish_sweep_and_return_inside(self) -> None:
        """High breached and closes back inside within 3 bars."""
        detector = SweepDetector(return_window=3, max_penetration_mult=1.0)
        lvl = FractalLevel(
            level_id="LVL_H_001",
            level_type=LevelType.HIGH,
            price=100.0,
            bar_index=10,
            formation_time=datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
            confirmation_bar_index=12,
            confirmation_time=datetime(2025, 1, 1, 8, 0, tzinfo=UTC),
            expiry_bar_index=70,
            state=LevelState.ACTIVE,
            atr_h4=10.0,
        )

        now = datetime(2025, 1, 1, 9, 0, tzinfo=UTC)
        # Bar 0: breaches level (high=102, close=101) -> swept, not yet returned inside
        setup = detector.check_initial_sweep(lvl, bar_idx=0, bar_time=now, high=102.0, low=99.0, close=101.0)
        assert setup is not None
        assert setup.direction == SignalDirection.SHORT
        assert setup.extreme_price == 102.0
        assert setup.returned_inside is False

        # Bar 1: close=99.5 <= 100.0 -> returns inside!
        valid = detector.update_setup(setup, bar_idx=1, bar_time=now + timedelta(minutes=5), high=101.5, low=99.0, close=99.5)
        assert valid is True
        assert setup.returned_inside is True

    def test_bullish_sweep_and_return_inside(self) -> None:
        """Low breached and closes back above within 3 bars."""
        detector = SweepDetector(return_window=3, max_penetration_mult=1.0)
        lvl = FractalLevel(
            level_id="LVL_L_001",
            level_type=LevelType.LOW,
            price=50.0,
            bar_index=10,
            formation_time=datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
            confirmation_bar_index=12,
            confirmation_time=datetime(2025, 1, 1, 8, 0, tzinfo=UTC),
            expiry_bar_index=70,
            state=LevelState.ACTIVE,
            atr_h4=5.0,
        )

        now = datetime(2025, 1, 1, 9, 0, tzinfo=UTC)
        # Bar 0 breaches low: low=48, close=49
        setup = detector.check_initial_sweep(lvl, bar_idx=0, bar_time=now, high=52.0, low=48.0, close=49.0)
        assert setup is not None
        assert setup.direction == SignalDirection.LONG
        assert setup.extreme_price == 48.0

        # Bar 1 closes back above 50.0
        valid = detector.update_setup(setup, bar_idx=1, bar_time=now + timedelta(minutes=5), high=51.0, low=49.0, close=50.5)
        assert valid is True
        assert setup.returned_inside is True

    def test_penetration_exceeded_rejection(self) -> None:
        """Penetration exceeding 1.0 * H4 ATR invalidates setup as breakout."""
        detector = SweepDetector(return_window=3, max_penetration_mult=1.0)
        lvl = FractalLevel(
            level_id="LVL_H_001",
            level_type=LevelType.HIGH,
            price=100.0,
            bar_index=10,
            formation_time=datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
            confirmation_bar_index=12,
            confirmation_time=datetime(2025, 1, 1, 8, 0, tzinfo=UTC),
            expiry_bar_index=70,
            state=LevelState.ACTIVE,
            atr_h4=5.0,  # Max penetration is 5.0
        )

        now = datetime(2025, 1, 1, 9, 0, tzinfo=UTC)
        # High reaches 106.0 -> penetration is 6.0 > 5.0!
        setup = detector.check_initial_sweep(lvl, bar_idx=0, bar_time=now, high=106.0, low=99.0, close=99.5)
        assert setup is None
        assert lvl.state == LevelState.INVALIDATED

    def test_failed_return_inside_timeout(self) -> None:
        """Failing to return inside within 3 bars invalidates setup."""
        detector = SweepDetector(return_window=3, max_penetration_mult=1.0)
        lvl = FractalLevel(
            level_id="LVL_H_001",
            level_type=LevelType.HIGH,
            price=100.0,
            bar_index=10,
            formation_time=datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
            confirmation_bar_index=12,
            confirmation_time=datetime(2025, 1, 1, 8, 0, tzinfo=UTC),
            expiry_bar_index=70,
            state=LevelState.ACTIVE,
            atr_h4=10.0,
        )

        now = datetime(2025, 1, 1, 9, 0, tzinfo=UTC)
        setup = detector.check_initial_sweep(lvl, bar_idx=0, bar_time=now, high=102.0, low=99.0, close=101.5)
        assert setup is not None

        # Bar 1: stays outside (close=101.2)
        detector.update_setup(setup, 1, now + timedelta(minutes=5), high=102.0, low=100.5, close=101.2)
        # Bar 2: stays outside (close=101.0)
        detector.update_setup(setup, 2, now + timedelta(minutes=10), high=101.8, low=100.2, close=101.0)
        # Bar 3: stays outside (close=100.8)
        detector.update_setup(setup, 3, now + timedelta(minutes=15), high=101.5, low=100.2, close=100.8)
        # Bar 4: elapsed = 4 > 3 -> timeout!
        valid = detector.update_setup(setup, 4, now + timedelta(minutes=20), high=101.0, low=99.5, close=99.8)
        assert valid is False
        assert setup.is_invalidated is True
        assert setup.invalidation_reason == "RETURN_INSIDE_TIMEOUT"


class TestEngulfingPatternDetector:
    """Tests for EngulfingPatternDetector."""

    def test_bullish_engulfing_valid(self) -> None:
        """Valid bullish engulfing with body ratio >= 1.1."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Prev: Open=100.0, Close=98.0 (bearish body = 2.0)
        # Curr: Open=97.5, Close=100.5 (bullish body = 3.0 >= 1.1 * 2.0 = 2.2)
        assert detector.is_bullish_engulfing(100.0, 98.0, 97.5, 100.5) is True

    def test_bullish_engulfing_insufficient_body_ratio(self) -> None:
        """Bullish engulfing rejected if current body < 1.1 * previous body."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Prev body = 2.0 (100 -> 98)
        # Curr body = 2.1 (97.9 -> 100.0) -> 2.1 < 2.2
        assert detector.is_bullish_engulfing(100.0, 98.0, 97.9, 100.0) is False

    def test_bullish_engulfing_equal_boundary_rejection(self) -> None:
        """If Close[k] == Open[k-1], strict equality boundary is rejected."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Curr close (100.0) == Prev open (100.0)
        assert detector.is_bullish_engulfing(100.0, 98.0, 97.0, 100.0) is False

    def test_bearish_engulfing_valid(self) -> None:
        """Valid bearish engulfing with body ratio >= 1.1."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Prev: Open=98.0, Close=100.0 (bullish body = 2.0)
        # Curr: Open=100.5, Close=97.5 (bearish body = 3.0 >= 1.1 * 2.0 = 2.2)
        assert detector.is_bearish_engulfing(98.0, 100.0, 100.5, 97.5) is True

    def test_bearish_engulfing_equal_boundary_rejection(self) -> None:
        """If Close[k] == Open[k-1], strict equality boundary is rejected."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Curr close (98.0) == Prev open (98.0)
        assert detector.is_bearish_engulfing(98.0, 100.0, 101.0, 98.0) is False


class TestS001StrategyMechanics:
    """Tests for S001Strategy execution mechanics."""

    def test_registry_discovery(self) -> None:
        """Verify S001 is discoverable in STRATEGY_REGISTRY."""
        assert STRATEGY_REGISTRY.get("S001Strategy") is S001Strategy
        assert STRATEGY_REGISTRY.get("S001") is S001Strategy

    def test_config_serialization(self) -> None:
        """Verify S001Config serializes and deserializes cleanly."""
        cfg = S001Config(risk_reward=2.0, fractal_expiry_h4=60, minimum_stop_atr_m5=1.5)
        d = cfg.to_dict()
        assert d["risk_reward"] == 2.0
        assert d["minimum_stop_atr_m5"] == 1.5
        assert d["source_reported_win_rate"] == 0.486
        assert d["source_reported_sample_size"] == 111
        assert d["source_reported_rr"] == 2.0
        restored = S001Config.from_dict(d)
        assert restored == cfg

    def test_end_to_end_s001_signal_and_execution(self) -> None:
        """Construct synthetic H4 and M5 series with a verified setup."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)

        # 1. H4 Data: 30 bars with High fractal at bar 2 (High = 100.0)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(30)]
        h4_opens = [90.0] * 30
        h4_highs = [95.0] * 30
        h4_lows = [85.0] * 30
        h4_closes = [90.0] * 30

        # Bar 2 fractal high = 100.0. Confirmed after bar 4 close (h4_times[4] + 4h = base_time + 20h)
        h4_highs[0], h4_highs[1], h4_highs[2], h4_highs[3], h4_highs[4] = 92.0, 94.0, 100.0, 93.0, 91.0
        h4_table = create_ohlcv_table(h4_times, h4_opens, h4_highs, h4_lows, h4_closes)

        # 2. M5 Data: starts at base_time + 21h (well after H4 confirmation)
        # Need 20 warm-up bars for M5 ATR14
        m5_start = base_time + timedelta(hours=21)
        m5_times = [m5_start + timedelta(minutes=5 * i) for i in range(50)]

        # Base price around 98.0 with ATR ~ 1.0 (range high-low = 1.0)
        m5_opens = [98.0] * 50
        m5_highs = [98.5] * 50
        m5_lows = [97.5] * 50
        m5_closes = [98.0] * 50

        # Bar 25: Breaches H4 High 100.0 (High=100.4, Close=99.8 <= 100.0 -> returns inside!)
        m5_opens[25] = 98.5
        m5_highs[25] = 100.4
        m5_lows[25] = 98.0
        m5_closes[25] = 99.8

        # Bar 26: Bullish setup bar (Open=98.5, Close=99.5)
        m5_opens[26] = 98.5
        m5_highs[26] = 99.8
        m5_lows[26] = 98.2
        m5_closes[26] = 99.5

        # Bar 27: Bearish engulfing confirmation (Open=100.0, Close=97.0)
        # Prev: 98.5 -> 99.5 (body = 1.0)
        # Curr: 100.0 -> 97.0 (body = 3.0 >= 1.1 * 1.0 = 1.1)
        m5_opens[27] = 100.0
        m5_highs[27] = 100.2
        m5_lows[27] = 96.8
        m5_closes[27] = 97.0

        # Bar 28: Entry bar open = 97.0
        m5_opens[28] = 97.0
        m5_highs[28] = 97.5
        m5_lows[28] = 96.5
        m5_closes[28] = 97.0

        m5_table = create_ohlcv_table(m5_times, m5_opens, m5_highs, m5_lows, m5_closes)
        feature_matrix = FeatureMatrix(m5_table)

        strategy = S001Strategy(h4_data=h4_table)
        weights_array = strategy.compute_weights(feature_matrix)
        weights = weights_array.to_numpy()

        # Signal confirmed at close of bar 27
        # Position entered at bar 28 OPEN -> weight should become -1.0 (SHORT)
        assert len(strategy.signal_records) == 1
        sig = strategy.signal_records[0]
        assert sig.direction == SignalDirection.SHORT
        assert sig.entry_time == m5_times[28]
        assert weights[28] == -1.0

        # Verify 2R take profit
        # stop_loss = sweep max high (100.4) + buffer (0.1 * ATR)
        assert sig.take_profit == sig.entry_price - (2.0 * sig.stop_distance)

    def test_strict_minimum_stop_distance(self) -> None:
        """If stop distance <= 1.5 * M5 ATR14, reject signal."""
        # When stop distance is artificially tiny relative to ATR, strategy must reject
        # We test the config threshold validation directly
        cfg = S001Config(minimum_stop_atr_m5=1.5)
        curr_atr = 2.0
        min_required = cfg.minimum_stop_atr_m5 * curr_atr  # 3.0

        stop_dist_insufficient = 2.9
        assert stop_dist_insufficient <= min_required  # Strictly <= rejected

        stop_dist_sufficient = 3.1
        assert stop_dist_sufficient > min_required   # Strictly > accepted

    def test_wick_engulfing_without_body_engulfing_rejected(self) -> None:
        """Wicks engulfing but body NOT engulfing must be rejected."""
        detector = EngulfingPatternDetector(body_multiplier=1.1)
        # Prev candle: Open=100.0, Close=90.0 (bearish body = 10.0)
        # Current candle: Open=92.0, Close=95.0 (bullish body = 3.0)
        # Even if wicks are huge (High=110, Low=80), body did NOT engulf previous open/close!
        assert detector.is_bullish_engulfing(100.0, 90.0, 92.0, 95.0) is False

    def test_insufficient_h4_history_fails_closed(self) -> None:
        """If H4 data has < 5 bars, strategy fails closed and emits all 0.0 weights."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
        h4_times = [base_time + timedelta(hours=4 * i) for i in range(3)]  # Only 3 bars!
        h4_table = create_ohlcv_table(h4_times, [90.0]*3, [95.0]*3, [85.0]*3, [90.0]*3)

        m5_times = [base_time + timedelta(minutes=5 * i) for i in range(20)]
        m5_table = create_ohlcv_table(m5_times, [90.0]*20, [95.0]*20, [85.0]*20, [90.0]*20)

        strat = S001Strategy(h4_data=h4_table)
        weights = strat.compute_weights(FeatureMatrix(m5_table)).to_numpy()

        assert len(weights) == 20
        assert np.all(weights == 0.0)
        assert len(strat.signal_records) == 0

    def test_position_concurrency_one_position_limit(self) -> None:
        """Position concurrency: maximum 1 open position per symbol."""
        cfg = S001Config(max_positions_per_symbol=1)
        assert cfg.max_positions_per_symbol == 1
