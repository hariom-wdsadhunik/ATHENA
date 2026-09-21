"""Comprehensive unit and behavioral test suite for scale-dependent volatility infrastructure.

Covers all 21 verification points:
1. Known analytical RV
2. Deterministic repeated calculation
3. Realized volatility = sqrt(RV)
4. Bipower variation
5. Zero-return series
6. Monotonic-price series
7. Duplicate timestamps
8. Unordered timestamps
9. NaN/Inf prices
10. Zero/negative prices
11. Insufficient observations
12. Unsupported scale
13. Missing bars
14. Non-contiguous returns
15. Session boundary behavior
16. Weekend/overnight separation
17. Scale aggregation
18. Provenance completeness
19. Deterministic signature output
20. Scaling diagnostic behavior
21. Failure-closed behavior
"""

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from athena.research.common.exceptions import (
    InsufficientObservationsError,
    InvalidPriceError,
    TimestampOrderError,
    UnsupportedScaleError,
)
from athena.research.common.scale import (
    AnnualizationConfig,
    BipowerVariationEstimator,
    RealizedVarianceEstimator,
    ScaleBar,
    ScaleDefinition,
    ScaleEstimator,
    VarianceScalingEstimator,
    VolatilitySignatureAnalyzer,
    aggregate_bars,
    extract_intraday_returns,
    validate_chronological_bars,
)


def _make_bar(
    dt: datetime,
    close: float,
    open_p: float | None = None,
    high: float | None = None,
    low: float | None = None,
    vol: float = 100.0,
) -> ScaleBar:
    """Helper to construct a valid ScaleBar with consistent bounds."""
    op = open_p if open_p is not None else close
    hi = high if high is not None else max(op, close) + 0.1
    lo = low if low is not None else min(op, close) - 0.1
    return ScaleBar(timestamp=dt, open=op, high=hi, low=lo, close=close, volume=vol)


def _make_series(
    start: datetime,
    prices: list[float],
    interval_minutes: int = 1,
) -> list[ScaleBar]:
    """Helper to generate a chronological sequence of ScaleBar instances."""
    bars = []
    for i, p in enumerate(prices):
        dt = start + timedelta(minutes=i * interval_minutes)
        bars.append(_make_bar(dt, p))
    return bars


class TestRealizedVarianceAnalytical:
    """Verification 1, 2, 3, 5, 6: Analytical RV, RVOL, determinism, zero-return, monotonic series."""

    def test_known_analytical_rv(self) -> None:
        """Verify RV against analytically computed log return sum of squares."""
        # Prices: 100, 105, 102, 108
        r1 = math.log(105.0 / 100.0)
        r2 = math.log(102.0 / 105.0)
        r3 = math.log(108.0 / 102.0)
        expected_rv = r1**2 + r2**2 + r3**2
        expected_rvol = math.sqrt(expected_rv)

        returns = np.array([r1, r2, r3], dtype=np.float64)
        rv, rvol = RealizedVarianceEstimator.calculate(returns)

        assert math.isclose(rv, expected_rv, rel_tol=1e-12)
        assert math.isclose(rvol, expected_rvol, rel_tol=1e-12)


    def test_deterministic_repeated_calculation(self) -> None:
        """Verify bitwise identical output across 10 repeated runs."""
        returns = np.array([0.001, -0.002, 0.0015, -0.0005, 0.003], dtype=np.float64)
        first_rv, first_rvol = RealizedVarianceEstimator.calculate(returns)

        for _ in range(10):
            rv, rvol = RealizedVarianceEstimator.calculate(returns)
            assert rv == first_rv
            assert rvol == first_rvol

    def test_realized_volatility_equals_sqrt_rv(self) -> None:
        """Verify RVOL is strictly equal to sqrt(RV)."""
        returns = np.array([0.012, -0.008, 0.015, -0.003], dtype=np.float64)
        rv, rvol = RealizedVarianceEstimator.calculate(returns)
        assert rvol == math.sqrt(rv)
        assert rvol >= 0.0

    def test_zero_return_series(self) -> None:
        """Verify zero variance on flat prices."""
        returns = np.zeros(20, dtype=np.float64)
        rv, rvol = RealizedVarianceEstimator.calculate(returns)
        assert rv == 0.0
        assert rvol == 0.0

    def test_monotonic_price_series(self) -> None:
        """Verify RV on monotonically increasing price series."""
        # Consecutive 1% increments
        n = 10
        r_step = math.log(1.01)
        returns = np.full(n, r_step, dtype=np.float64)
        expected_rv = n * (r_step**2)

        rv, rvol = RealizedVarianceEstimator.calculate(returns)
        assert math.isclose(rv, expected_rv, rel_tol=1e-12)
        assert math.isclose(rvol, math.sqrt(expected_rv), rel_tol=1e-12)


class TestBipowerVariation:
    """Verification 4: Bipower variation formula, jump robustness."""

    def test_known_analytical_bv(self) -> None:
        """Verify BV against exact manual formula."""
        returns = np.array([0.01, -0.02, 0.015], dtype=np.float64)
        # N = 3, N/(N-1) = 3/2 = 1.5
        # Adjacent products: |0.01|*|-0.02| = 0.0002, |-0.02|*|0.015| = 0.0003 -> sum = 0.0005
        # BV = (pi / 2) * 1.5 * 0.0005
        expected_bv = (math.pi / 2.0) * 1.5 * 0.0005

        bv = BipowerVariationEstimator.calculate(returns)
        assert math.isclose(bv, expected_bv, rel_tol=1e-12)

    def test_bv_jump_robustness(self) -> None:
        """Verify that an isolated large price jump inflates RV much more than BV."""
        # Continuous small returns
        small_returns = np.full(50, 0.001, dtype=np.float64)
        rv_clean, _ = RealizedVarianceEstimator.calculate(small_returns)
        bv_clean = BipowerVariationEstimator.calculate(small_returns)

        # Inject single large jump in middle
        jump_returns = small_returns.copy()
        jump_returns[25] = 0.05  # 50x normal return

        rv_jump, _ = RealizedVarianceEstimator.calculate(jump_returns)
        bv_jump = BipowerVariationEstimator.calculate(jump_returns)

        # RV should jump dramatically because (0.05)^2 = 0.0025 dominates the entire sum
        # BV is attenuated because the jump only enters two adjacent products paired with 0.001
        rv_ratio = rv_jump / rv_clean
        bv_ratio = bv_jump / bv_clean
        assert rv_ratio > bv_ratio * 5.0  # RV inflation substantially exceeds BV inflation


class TestBarValidationAndTimestampContract:
    """Verification 7, 8, 9, 10: Duplicate timestamps, unordered timestamps, NaN/Inf, invalid prices."""

    def test_duplicate_timestamps_rejected(self) -> None:
        """Verify TimestampOrderError on identical timestamps."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        bars = [
            _make_bar(t0, 100.0),
            _make_bar(t0, 101.0),
        ]
        with pytest.raises(TimestampOrderError, match="Duplicate timestamp"):
            validate_chronological_bars(bars)

    def test_unordered_timestamps_rejected(self) -> None:
        """Verify TimestampOrderError on non-chronological order."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        t1 = datetime(2024, 1, 15, 8, 1, tzinfo=UTC)
        bars = [
            _make_bar(t1, 101.0),
            _make_bar(t0, 100.0),
        ]
        with pytest.raises(TimestampOrderError, match="Non-chronological timestamp"):
            validate_chronological_bars(bars)

    def test_nan_or_inf_prices_rejected(self) -> None:
        """Verify InvalidPriceError when NaN or Inf prices are provided."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        with pytest.raises(InvalidPriceError, match="Non-finite"):
            ScaleBar(timestamp=t0, open=float("nan"), high=101.0, low=99.0, close=100.0)

        with pytest.raises(InvalidPriceError, match="Non-finite"):
            ScaleBar(timestamp=t0, open=100.0, high=float("inf"), low=99.0, close=100.0)

    def test_zero_or_negative_prices_rejected(self) -> None:
        """Verify InvalidPriceError when price <= 0."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        with pytest.raises(InvalidPriceError, match="strictly positive"):
            ScaleBar(timestamp=t0, open=0.0, high=101.0, low=99.0, close=100.0)

        with pytest.raises(InvalidPriceError, match="strictly positive"):
            ScaleBar(timestamp=t0, open=100.0, high=101.0, low=-1.0, close=100.0)

    def test_high_low_boundary_violation_rejected(self) -> None:
        """Verify InvalidPriceError when high < max(open, close) or low > min(open, close)."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        with pytest.raises(InvalidPriceError, match="High .* cannot be less than"):
            ScaleBar(timestamp=t0, open=105.0, high=102.0, low=98.0, close=100.0)

        with pytest.raises(InvalidPriceError, match="Low .* cannot be greater than"):
            ScaleBar(timestamp=t0, open=100.0, high=105.0, low=102.0, close=101.0)


class TestScaleAndObservationsContract:
    """Verification 11, 12, 13, 14: Insufficient observations, unsupported scale, missing bars, non-contiguous returns."""

    def test_insufficient_observations_rv(self) -> None:
        """Verify InsufficientObservationsError on empty returns."""
        with pytest.raises(InsufficientObservationsError, match="at least 1 return"):
            RealizedVarianceEstimator.calculate(np.empty(0))

    def test_insufficient_observations_bv(self) -> None:
        """Verify InsufficientObservationsError when returns < 2 for BV."""
        with pytest.raises(InsufficientObservationsError, match="at least 2 return"):
            BipowerVariationEstimator.calculate(np.array([0.01]))

    def test_unsupported_scale(self) -> None:
        """Verify UnsupportedScaleError when requested scale is not integer multiple."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        bars = _make_series(t0, [100.0, 101.0, 102.0], interval_minutes=5)
        # Requesting 7m scale from 5m base timeframe
        with pytest.raises(UnsupportedScaleError, match="must be an exact integer multiple"):
            aggregate_bars(bars, target_scale_minutes=7, base_timeframe_minutes=5)

    def test_missing_bars_and_non_contiguous_returns(self) -> None:
        """Verify that intraday missing bar gap is excluded from returns and counted in missingness."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        # Bars at minute 0, 1, 2, then skip to minute 10 (gap of 8 minutes)
        bars = [
            _make_bar(t0, 100.0),
            _make_bar(t0 + timedelta(minutes=1), 101.0),
            _make_bar(t0 + timedelta(minutes=2), 102.0),
            _make_bar(t0 + timedelta(minutes=10), 105.0),
            _make_bar(t0 + timedelta(minutes=11), 106.0),
        ]
        intra_r, inter_r, missing = extract_intraday_returns(bars, scale_minutes=1)

        # Contiguous returns: (0->1), (1->2), (10->11) = 3 returns
        assert len(intra_r) == 3
        # Intersession returns = 0 (same day, 8 min gap < 120 min)
        assert len(inter_r) == 0
        # Missing count should be approximately 7 missed intervals
        assert missing >= 7


class TestSessionAndGapSeparation:
    """Verification 15, 16: Session boundaries, weekend/overnight separation."""

    def test_overnight_gap_separation(self) -> None:
        """Verify that returns spanning across days are isolated into intersession returns."""
        day1 = datetime(2024, 1, 15, 16, 0, tzinfo=UTC)  # Monday close
        day2 = datetime(2024, 1, 16, 8, 0, tzinfo=UTC)   # Tuesday open
        day2_bar2 = datetime(2024, 1, 16, 8, 1, tzinfo=UTC)

        bars = [
            _make_bar(day1, 100.0),
            _make_bar(day2, 102.0, open_p=101.5),  # 1.5% overnight gap open
            _make_bar(day2_bar2, 103.0),
        ]

        intra_r, inter_r, _ = extract_intraday_returns(bars, scale_minutes=1, separate_sessions=True)

        # Intrasession: only day2 -> day2_bar2
        assert len(intra_r) == 1
        assert math.isclose(intra_r[0], math.log(103.0 / 102.0), rel_tol=1e-12)

        # Intersession: day1 close to day2 open
        assert len(inter_r) == 1
        assert math.isclose(inter_r[0], math.log(101.5 / 100.0), rel_tol=1e-12)

    def test_weekend_gap_separation(self) -> None:
        """Verify Friday close to Monday open is categorized as intersession."""
        friday_close = datetime(2024, 1, 19, 21, 0, tzinfo=UTC)
        monday_open = datetime(2024, 1, 22, 6, 0, tzinfo=UTC)
        monday_bar2 = datetime(2024, 1, 22, 6, 1, tzinfo=UTC)

        bars = [
            _make_bar(friday_close, 100.0),
            _make_bar(monday_open, 104.0, open_p=103.0),
            _make_bar(monday_bar2, 104.5),
        ]

        intra_r, inter_r, _ = extract_intraday_returns(bars, scale_minutes=1, separate_sessions=True)
        assert len(intra_r) == 1
        assert len(inter_r) == 1
        assert math.isclose(inter_r[0], math.log(103.0 / 100.0), rel_tol=1e-12)


class TestAggregationAndSubsampling:
    """Verification 17: Scale aggregation correctness."""

    def test_aggregation_ohlc_invariants(self) -> None:
        """Verify 5-minute aggregation from 1-minute bars preserves exact OHLC bounds."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        m1_bars = [
            ScaleBar(timestamp=t0, open=100.0, high=102.0, low=99.0, close=101.0, volume=10.0),
            ScaleBar(timestamp=t0 + timedelta(minutes=1), open=101.0, high=104.0, low=100.5, close=103.0, volume=15.0),
            ScaleBar(timestamp=t0 + timedelta(minutes=2), open=103.0, high=103.5, low=98.0, close=98.5, volume=20.0),
            ScaleBar(timestamp=t0 + timedelta(minutes=3), open=98.5, high=100.0, low=98.0, close=99.5, volume=5.0),
            ScaleBar(timestamp=t0 + timedelta(minutes=4), open=99.5, high=101.0, low=99.0, close=100.5, volume=25.0),
        ]

        agg = aggregate_bars(m1_bars, target_scale_minutes=5, base_timeframe_minutes=1)
        assert len(agg) == 1
        b = agg[0]
        assert b.timestamp == t0
        assert b.open == 100.0
        assert b.high == 104.0
        assert b.low == 98.0
        assert b.close == 100.5
        assert b.volume == 75.0

    def test_subsample_averaging(self) -> None:
        """Verify shifted-grid subsample averaging calculates variance across all partitions."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        prices = [100.0 + i * 0.1 for i in range(20)]
        bars = _make_series(t0, prices, interval_minutes=1)

        estimator = ScaleEstimator(
            scale_minutes=2,
            base_timeframe_minutes=1,
            subsample_averaging=True,
        )
        res = estimator.estimate(bars, symbol="TEST")
        assert res.realized_variance > 0.0
        assert res.realized_volatility == math.sqrt(res.realized_variance)

    def test_annualization_config(self) -> None:
        """Verify explicit annualization factor calculation and provenance recording."""
        cfg = AnnualizationConfig(enabled=True, trading_days_per_year=252.0, session_hours_per_day=8.0)
        expected_factor = math.sqrt(252.0 * (24.0 / 8.0))
        assert math.isclose(cfg.factor(), expected_factor, rel_tol=1e-12)

        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        prices = [100.0 + i * 0.1 for i in range(10)]
        bars = _make_series(t0, prices, interval_minutes=1)

        estimator = ScaleEstimator(scale_minutes=1, annualization_config=cfg)
        res = estimator.estimate(bars, symbol="TEST")
        assert res.annualized_realized_volatility is not None
        assert math.isclose(
            res.annualized_realized_volatility,
            res.realized_volatility * expected_factor,
            rel_tol=1e-12,
        )



class TestProvenanceAndSignature:
    """Verification 18, 19: Provenance completeness, deterministic signature output."""

    def test_provenance_completeness(self) -> None:
        """Verify ScaleEstimatorResult contains full cryptographic provenance."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        prices = [100.0 + i * 0.1 for i in range(30)]
        bars = _make_series(t0, prices, interval_minutes=1)

        estimator = ScaleEstimator(scale_minutes=1)
        res = estimator.estimate(bars, symbol="EURUSD", base_timeframe="1m")

        prov = res.provenance
        assert prov.symbol == "EURUSD"
        assert prov.base_timeframe == "1m"
        assert prov.scale_minutes == 1
        assert prov.scale_definition == ScaleDefinition.SAMPLING_INTERVAL
        assert len(prov.provenance_hash) == 64
        assert len(prov.input_fingerprint) == 64
        assert prov.total_observations == 30
        assert prov.valid_returns == 29

    def test_deterministic_signature_output(self) -> None:
        """Verify VolatilitySignatureAnalyzer produces identical curves and hashes across runs."""
        t0 = datetime(2024, 1, 15, 8, 0, tzinfo=UTC)
        # Deterministic oscillating price path
        prices = [100.0 + math.sin(i * 0.1) * 2.0 for i in range(120)]
        bars = _make_series(t0, prices, interval_minutes=1)

        analyzer = VolatilitySignatureAnalyzer(
            scales_minutes=[1, 2, 5, 10, 15],
            base_timeframe_minutes=1,
        )

        res1 = analyzer.compute_signature(bars, symbol="GBPUSD", base_timeframe="1m")
        res2 = analyzer.compute_signature(bars, symbol="GBPUSD", base_timeframe="1m")

        assert res1.provenance_hash == res2.provenance_hash
        assert len(res1.curve) == 5
        for pt1, pt2 in zip(res1.curve, res2.curve, strict=True):
            assert pt1.scale_minutes == pt2.scale_minutes
            assert pt1.realized_variance == pt2.realized_variance
            assert pt1.realized_volatility == pt2.realized_volatility


class TestVarianceScalingDiagnostic:
    """Verification 20: Scaling diagnostic behavior, interpretation limitations."""

    def test_variance_scaling_on_simulated_diffusion(self) -> None:
        """Verify variance ratio ~ 1.0 and alpha ~ 1.0 on deterministic uncorrelated steps."""
        # Create deterministic pseudo-random steps with zero serial correlation
        np.random.seed(42)
        returns = np.random.normal(0.0, 0.001, size=2000)

        estimator = VarianceScalingEstimator(horizons=[1, 2, 4, 8, 16])
        result = estimator.estimate_from_returns(returns, symbol="TEST")

        # Under random walk, alpha should be near 1.0 (H ~ 0.5)
        assert 0.85 <= result.scaling_exponent <= 1.15
        assert 0.40 <= result.implied_hurst_exponent <= 0.60
        assert 0.85 <= result.variance_ratios[2] <= 1.15
        assert 0.80 <= result.variance_ratios[4] <= 1.20
        assert "not a causal proof" in result.interpretation_note


class TestFailureClosedBehavior:
    """Verification 21: Failure-closed behavior across edge cases."""

    def test_empty_bars_fails_closed(self) -> None:
        estimator = ScaleEstimator(scale_minutes=1)
        with pytest.raises(InsufficientObservationsError, match="Zero bars"):
            estimator.estimate([])

    def test_invalid_negative_variance_fails_closed(self) -> None:
        with pytest.raises(ValueError, match="non-finite"):
            RealizedVarianceEstimator.calculate(np.array([1.0, float("nan")]))
