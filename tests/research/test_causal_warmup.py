"""Behavioral and contract verification suite for causal pre-sample ATR warm-up.

Verifies:
1. Exact 14-day minimum accepted
2. 13-day warm-up rejected
3. 28-day warm-up accepted when explicitly configured
4. Warm-up observations excluded from study output
5. Prior-close True Range correctness
6. Monday/Friday gap handling
7. Lag-1 temporal alignment
8. Contemporaneous-leakage prevention
9. Future-data lookahead prevention
10. Incomplete warm-up rejection
11. Deterministic repeated calculation
12. Provenance metadata emission
13. Fail-closed execution with zero successful research output
14. Integration with actual existing research-domain objects
"""

from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pytest

from athena.research.common import (
    CALCULATION_VERSION,
    CANONICAL_MINIMUM_WARMUP_DAYS,
    CausalATRCalculator,
    DailyBar,
    InsufficientPreSampleError,
    PreSampleWindowConfig,
)
from athena.research.r001.models import (
    SessionObservation,
    SessionType,
    TradingDayBlock,
)
from athena.research.r002.models import GateStatus, SessionTriplet
from athena.research.r002.robustness import evaluate_gate4_regime_invariance


def _create_synthetic_daily_bars(
    start_date: date,
    count: int,
    base_price: float = 100.0,
    daily_range: float = 2.0,
    skip_weekends: bool = True,
) -> list[DailyBar]:
    """Create a list of synthetic DailyBar instances with strictly valid dates and prices."""
    bars: list[DailyBar] = []
    curr_date = start_date
    while len(bars) < count:
        if skip_weekends and curr_date.weekday() >= 5:
            curr_date += timedelta(days=1)
            continue
        high_val = base_price + daily_range / 2.0
        low_val = base_price - daily_range / 2.0
        close_val = base_price + 0.1
        bars.append(DailyBar(trading_date=curr_date, high_price=high_val, low_price=low_val, close_price=close_val))
        curr_date += timedelta(days=1)
    return bars


def _create_trading_day_blocks(
    start_date: date,
    count: int,
    base_price: float = 100.0,
    daily_range: float = 2.0,
    seed: int = 42,
) -> list[TradingDayBlock]:
    """Create R001 TradingDayBlock instances for testing domain object integration."""
    rng = np.random.default_rng(seed)
    blocks: list[TradingDayBlock] = []
    curr_date = start_date
    while len(blocks) < count:
        if curr_date.weekday() >= 5:
            curr_date += timedelta(days=1)
            continue

        r = float(rng.uniform(1.0, 5.0))
        high_val = base_price + r / 2.0
        low_val = base_price - r / 2.0
        close_val = base_price + float(rng.uniform(-0.4, 0.4))

        dummy_dt = datetime.combine(curr_date, time(0, 0))
        asian = SessionObservation(
            trading_date=curr_date,
            session_type=SessionType.ASIAN,
            dataset_id="DS_TEST",
            symbol="TEST",
            timeframe="1m",
            start_time=dummy_dt,
            end_time=dummy_dt + timedelta(hours=8),
            open_price=base_price,
            high_price=high_val - 0.2,
            low_price=low_val + 0.2,
            close_price=base_price,
            bars_count=480,
        )
        london = SessionObservation(
            trading_date=curr_date,
            session_type=SessionType.LONDON,
            dataset_id="DS_TEST",
            symbol="TEST",
            timeframe="1m",
            start_time=dummy_dt + timedelta(hours=8),
            end_time=dummy_dt + timedelta(hours=16),
            open_price=base_price,
            high_price=high_val,
            low_price=low_val,
            close_price=base_price + 0.05,
            bars_count=480,
        )
        ny = SessionObservation(
            trading_date=curr_date,
            session_type=SessionType.NEW_YORK,
            dataset_id="DS_TEST",
            symbol="TEST",
            timeframe="1m",
            start_time=dummy_dt + timedelta(hours=16),
            end_time=dummy_dt + timedelta(hours=24),
            open_price=base_price + 0.05,
            high_price=high_val - 0.1,
            low_price=low_val + 0.1,
            close_price=close_val,
            bars_count=480,
        )
        blocks.append(
            TradingDayBlock(
                trading_date=curr_date,
                asian=asian,
                london=london,
                new_york=ny,
            )
        )
        curr_date += timedelta(days=1)
    return blocks


class TestCausalATRWarmup:
    """Behavioral and contract test suite for CausalATRCalculator."""

    def test_config_validation(self) -> None:
        """Test PreSampleWindowConfig validation rules."""
        cfg = PreSampleWindowConfig()
        assert cfg.warmup_days_required == CANONICAL_MINIMUM_WARMUP_DAYS
        assert cfg.min_warmup_days == CANONICAL_MINIMUM_WARMUP_DAYS
        assert cfg.atr_period == 14

        # Cannot set min_warmup_days < 14
        with pytest.raises(ValueError, match="min_warmup_days cannot be less than"):
            PreSampleWindowConfig(min_warmup_days=10)

        # Cannot set warmup_days_required < min_warmup_days
        with pytest.raises(ValueError, match="warmup_days_required .* cannot be less than"):
            PreSampleWindowConfig(warmup_days_required=10, min_warmup_days=14)

        # Cannot modify ATR period away from 14
        with pytest.raises(ValueError, match="Canonical ATR period must be 14"):
            PreSampleWindowConfig(atr_period=20)

    def test_1_exact_14_day_minimum_accepted(self) -> None:
        """Requirement 1: Exactly 14 days pre-sample warm-up is accepted and valid."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=24)
        warmup = bars[:14]
        study = bars[14:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr = calc.compute_causal_lag1_atr(warmup, study, symbol="TEST")

        assert len(atr) == 10
        assert np.all(np.isfinite(atr))
        assert np.all(atr > 0.0)

    def test_2_13_days_rejected(self) -> None:
        """Requirement 2: 13 days pre-sample warm-up raises InsufficientPreSampleError."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=23)
        warmup = bars[:13]
        study = bars[13:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        with pytest.raises(InsufficientPreSampleError) as excinfo:
            calc.compute_causal_lag1_atr(warmup, study, symbol="TEST")

        assert excinfo.value.available_days == 13
        assert excinfo.value.required_days == 14
        assert excinfo.value.symbol == "TEST"

    def test_3_28_days_accepted_when_configured(self) -> None:
        """Requirement 3: 28 days accepted when explicitly configured as target."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=38)
        warmup = bars[:28]
        study = bars[28:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=28))
        atr = calc.compute_causal_lag1_atr(warmup, study, symbol="EURUSD")

        assert len(atr) == 10
        assert np.all(np.isfinite(atr))
        assert calc.last_provenance is not None
        assert calc.last_provenance.warmup_days_required == 28
        assert calc.last_provenance.warmup_trading_days_consumed == 28

    def test_4_warmup_observations_excluded_from_study_output(self) -> None:
        """Requirement 4: Warm-up days are never emitted in the study output."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=34)
        warmup = bars[:14]
        study = bars[14:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr = calc.compute_causal_lag1_atr(warmup, study)

        # Output length must match study days exactly, excluding warm-up
        assert len(atr) == len(study)
        assert len(atr) == 20

    def test_5_prior_close_true_range_correctness(self) -> None:
        """Requirement 5: Overnight gap expands True Range according to Wilder's formula."""
        # Warmup has 14 constant bars of range 2.0 (H=101, L=99, C=100.1)
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=14, base_price=100.0, daily_range=2.0)
        warmup = bars

        # Day 0 opens with a big gap: prev close = 100.1, today H=110, L=108, C=109
        # H - L = 2.0, but |H - prev_C| = |110 - 100.1| = 9.9
        # TR_0 must be 9.9, not 2.0!
        study_day0 = DailyBar(trading_date=date(2024, 1, 22), high_price=110.0, low_price=108.0, close_price=109.0)
        study_day1 = DailyBar(trading_date=date(2024, 1, 23), high_price=110.0, low_price=108.0, close_price=109.0)
        study = [study_day0, study_day1]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr = calc.compute_causal_lag1_atr(warmup, study)

        # Output[0] is ATR_{14, -1} available at start of Day 0, which is based on warmup TRs (all ~2.0)
        assert pytest.approx(atr[0], rel=1e-3) == 2.0

        # Output[1] is ATR_{14, 0} available at start of Day 1, which incorporates Day 0's TR = 9.9!
        # Expected Wilder ATR: (2.0 * 13 + 9.9) / 14 = (26.0 + 9.9) / 14 = 35.9 / 14 ≈ 2.5642857
        expected_atr1 = (atr[0] * 13.0 + 9.9) / 14.0
        assert pytest.approx(atr[1], rel=1e-4) == expected_atr1
        assert atr[1] > atr[0]

    def test_6_monday_friday_gap_handling(self) -> None:
        """Requirement 6: Monday session uses Friday New York close across weekend gap."""
        # 15 trading days starting Monday 2024-01-01 ends on Friday 2024-01-19
        friday_date = date(2024, 1, 19)
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=15, base_price=100.0, daily_range=2.0)
        assert bars[-1].trading_date == friday_date

        # Monday is 2024-01-22
        monday_date = date(2024, 1, 22)
        study_monday = DailyBar(trading_date=monday_date, high_price=105.0, low_price=103.0, close_price=104.0)
        study_tuesday = DailyBar(trading_date=date(2024, 1, 23), high_price=105.0, low_price=103.0, close_price=104.0)

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr = calc.compute_causal_lag1_atr(bars, [study_monday, study_tuesday])

        # Friday close was 100.1. Monday H=105, L=103.
        # True Range on Monday = max(105-103, |105-100.1|, |103-100.1|) = max(2, 4.9, 2.9) = 4.9.
        # Output[1] (Tuesday Lag-1 ATR) must incorporate TR_Monday = 4.9
        expected_tuesday_atr = (atr[0] * 13.0 + 4.9) / 14.0
        assert pytest.approx(atr[1], rel=1e-4) == expected_tuesday_atr

    def test_7_lag1_alignment(self) -> None:
        """Requirement 7: Output[i] is strictly ATR evaluated at the close of day i-1."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=24)
        warmup = bars[:14]
        study = bars[14:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr = calc.compute_causal_lag1_atr(warmup, study)

        assert len(atr) == len(study)
        # All warmup True Ranges were 2.0, so initial ATR at day -1 is 2.0
        assert pytest.approx(atr[0], rel=1e-4) == 2.0

    def test_8_contemporaneous_leakage_prevention(self) -> None:
        """Requirement 8: Modifying Day t's prices has ZERO impact on output[t]."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=20)
        warmup = bars[:14]
        study1 = list(bars[14:])

        # Create copy of study with extreme flash crash / spike on Day 0
        study2 = list(bars[14:])
        original_day0 = study2[0]
        study2[0] = DailyBar(
            trading_date=original_day0.trading_date,
            high_price=original_day0.high_price + 1000.0,
            low_price=original_day0.low_price - 50.0,
            close_price=original_day0.close_price + 500.0,
        )

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr1 = calc.compute_causal_lag1_atr(warmup, study1)
        atr2 = calc.compute_causal_lag1_atr(warmup, study2)

        # Output[0] must be BITWISE IDENTICAL despite massive Day 0 volatility!
        assert atr1[0] == atr2[0]
        # Only subsequent days should reflect the Day 0 shock
        assert atr2[1] > atr1[1]

    def test_9_future_data_lookahead_prevention(self) -> None:
        """Requirement 9: Modifying future days has ZERO impact on past ATR values."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=25)
        warmup = bars[:14]
        study1 = list(bars[14:])

        # Mutate day 5 in study2
        study2 = list(bars[14:])
        day5 = study2[5]
        study2[5] = DailyBar(
            trading_date=day5.trading_date,
            high_price=day5.high_price * 2.0,
            low_price=day5.low_price * 0.5,
            close_price=day5.close_price * 1.5,
        )

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr1 = calc.compute_causal_lag1_atr(warmup, study1)
        atr2 = calc.compute_causal_lag1_atr(warmup, study2)

        # Days 0, 1, 2, 3, 4, 5 must be 100% identical
        for idx in range(6):
            assert atr1[idx] == atr2[idx]

        # Day 6 reflects the shock from Day 5
        assert atr2[6] > atr1[6]

    def test_10_incomplete_warmup_rejection(self) -> None:
        """Requirement 10: Incomplete bars in warm-up are filtered, triggering fail-closed if depth is deficient."""
        bars: list[Any] = _create_synthetic_daily_bars(date(2024, 1, 1), count=14)
        # Introduce an invalid/corrupt bar into warm-up
        bars[5] = {"trading_date": date(2024, 1, 8), "high_price": 50.0, "low_price": 60.0, "close_price": 55.0}  # high < low!

        study = _create_synthetic_daily_bars(date(2024, 1, 22), count=5)

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        # With 1 bar corrupted, only 13 valid bars remain -> must fail closed!
        with pytest.raises(InsufficientPreSampleError) as excinfo:
            calc.compute_causal_lag1_atr(bars, study)

        assert excinfo.value.available_days == 13
        assert excinfo.value.required_days == 14

    def test_11_deterministic_repeated_calculation(self) -> None:
        """Requirement 11: Consecutive repeated calculations produce bitwise identical outputs."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=30)
        warmup = bars[:14]
        study = bars[14:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr1, prov1 = calc.compute_causal_lag1_atr_with_provenance(warmup, study, symbol="GBPUSD", dataset_id="DS_01")
        atr2, prov2 = calc.compute_causal_lag1_atr_with_provenance(warmup, study, symbol="GBPUSD", dataset_id="DS_01")

        np.testing.assert_array_equal(atr1, atr2)
        assert prov1.provenance_hash == prov2.provenance_hash
        assert prov1.to_dict() == prov2.to_dict()

    def test_12_provenance_metadata(self) -> None:
        """Requirement 12: Provenance metadata is fully populated with exact values."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=24)
        warmup = bars[:14]
        study = bars[14:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        atr, prov = calc.compute_causal_lag1_atr_with_provenance(
            warmup,
            study,
            dataset_id="DS_EURUSD_TEST",
            symbol="EURUSD",
            timeframe="15m",
        )

        assert prov.dataset_id == "DS_EURUSD_TEST"
        assert prov.symbol == "EURUSD"
        assert prov.timeframe == "15m"
        assert prov.warmup_days_required == 14
        assert prov.warmup_days_available == 14
        assert prov.warmup_trading_days_consumed == 14
        assert prov.study_trading_days_evaluated == 10
        assert prov.study_start_date == str(study[0].trading_date)
        assert prov.study_end_date == str(study[-1].trading_date)
        assert prov.calculation_version == CALCULATION_VERSION
        assert len(prov.provenance_hash) == 64

    def test_13_fail_closed_execution_with_zero_research_output(self) -> None:
        """Requirement 13: Execution aborts with zero research output when history is insufficient."""
        bars = _create_synthetic_daily_bars(date(2024, 1, 1), count=10)
        warmup = bars[:5]
        study = bars[5:]

        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        with pytest.raises(InsufficientPreSampleError):
            calc.compute_causal_lag1_atr(warmup, study)

        # Ensure last_provenance was not populated with success
        assert calc.last_provenance is None

    def test_14_integration_with_existing_research_domain_objects(self) -> None:
        """Requirement 14: Integrates with R001 TradingDayBlock and R002 evaluate_gate4_regime_invariance."""
        # 1. Create R001 TradingDayBlock instances
        blocks = _create_trading_day_blocks(date(2024, 1, 1), count=120)
        warmup_blocks = blocks[:14]
        study_blocks = blocks[14:]

        # 2. Compute strictly causal Lag-1 ATR using TradingDayBlock objects
        calc = CausalATRCalculator(PreSampleWindowConfig(warmup_days_required=14))
        daily_atr = calc.compute_causal_lag1_atr(
            warmup_blocks,
            study_blocks,
            dataset_id="DS_TEST_INTEG",
            symbol="XAUUSD",
        )

        assert len(daily_atr) == len(study_blocks)
        assert np.all(np.isfinite(daily_atr))

        # 3. Create matched SessionTriplet objects corresponding to study_blocks
        triplets: list[SessionTriplet] = []
        rng = np.random.default_rng(42)
        for b in study_blocks:
            triplets.append(
                SessionTriplet(
                    trading_date=b.trading_date,
                    asian_nsr=float(rng.uniform(0.005, 0.010)),
                    london_nsr=float(rng.uniform(0.012, 0.020)),
                    ny_nsr=float(rng.uniform(0.010, 0.018)),
                )
            )

        # 4. Feed directly into R002 evaluate_gate4_regime_invariance
        g4 = evaluate_gate4_regime_invariance(triplets, daily_atr=daily_atr, operational_floor=30)
        assert g4.status == GateStatus.PASS
        assert "r_rb > 0 across all 3 macro volatility terciles" in g4.details
