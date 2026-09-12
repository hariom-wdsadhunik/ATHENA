"""Controlled Synthetic Acceptance Test Suite for ATHENA R001 Methodology Closure.

Verifies ratified scientific methodology implementations:
- Family B: Directional Contingency, Yates vs Fisher fallback, Haldane-Anscombe correction,
  phi coefficient, zero-return pairwise exclusion, calendar adjacency (weekend/holiday exclusion),
  fixed M=42 Benjamini-Hochberg FDR adjustment.
- Family C: Exploratory Multi-Horizon PBER (1h, 4h), fail-closed NO_BREAKOUT != 0.0,
  boundary perturbations (+-15m, +-30m, +-60m), strict p-value exclusion firewall.
- Robustness: Discrete 4-gate evaluator (Gate 1 Symbol Concordance, Gate 2 Timeframe Stability,
  Gate 3 Temporal Split Half, Gate 4 ATR_14 Volatility Regimes), Section 10 Decision Framework verdicts.
"""

from datetime import UTC, date, datetime, timedelta

import numpy as np

from athena.research.r001.models import (
    DatasetReference,
    FamilyBTransitionSummary,
    PrimaryHypothesisSummary,
    R001DatasetResult,
    R001GlobalFamilyAResult,
    R001LocalFamilyAResult,
    R001StudyResult,
    SessionObservation,
    SessionType,
    StatisticalResultStatus,
    TradingDayBlock,
)
from athena.research.r001.orchestrator import R001Orchestrator, adjust_family_b_bh
from athena.research.r001.robustness import RobustnessEngine
from athena.research.r001.sensitivity import FamilyCSensitivityEngine
from athena.research.r001.stats import (
    DirectionalContingencyResult,
    directional_contingency_test,
)
from athena.research.r001.transitions import FamilyBTransitionEngine

# ==============================================================================
# 1. FAMILY B STATISTICAL TESTS
# ==============================================================================

def test_directional_contingency_known_table_yates() -> None:
    """Verify 2x2 contingency test with expected frequencies >= 5 uses Yates-corrected Chi-Square."""
    # Construct sequence giving 2x2:
    # prev: [1]*20 + [-1]*20, next: [1]*15 + [-1]*5 + [1]*5 + [-1]*15
    # a=15, b=5, c=5, d=15. All expected = 10.0 >= 5
    prev = [1.0] * 15 + [1.0] * 5 + [-1.0] * 5 + [-1.0] * 15
    nxt = [1.0] * 15 + [-1.0] * 5 + [1.0] * 5 + [-1.0] * 15

    res: DirectionalContingencyResult = directional_contingency_test(prev, nxt)

    assert res.table == ((15, 5), (5, 15))
    assert res.test_used == "PEARSON_YATES"
    assert res.p_value < 0.01
    assert res.phi_coefficient > 0.4  # Strong positive association
    assert res.odds_ratio > 1.0
    assert res.odds_ratio_ci_lower is not None and res.odds_ratio_ci_lower > 1.0
    assert res.odds_ratio_ci_upper is not None and res.odds_ratio_ci_upper > res.odds_ratio_ci_lower
    assert res.n_zero_excluded == 0
    assert res.sample_size_n == 40


def test_directional_contingency_fisher_fallback_on_sparse_cells() -> None:
    """Verify fallback to Fisher's Exact test when any expected cell frequency < 5."""
    # Construct sparse table: a=2, b=1, c=1, d=6 -> N=10, row1=3, col1=3 -> E11 = 3*3/10 = 0.9 < 5
    prev = [1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0]
    nxt = [1.0, 1.0, -1.0, 1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0]

    res = directional_contingency_test(prev, nxt)

    assert res.test_used == "FISHER_EXACT"
    assert 0.0 <= res.p_value <= 1.0
    assert res.sample_size_n == 10


def test_directional_contingency_haldane_anscombe_zero_cell() -> None:
    """Verify Haldane-Anscombe +0.5 correction prevents division by zero in odds ratio."""
    # Table with a zero cell: a=10, b=0, c=5, d=10
    prev = [1.0] * 10 + [-1.0] * 15
    nxt = [1.0] * 10 + [1.0] * 5 + [-1.0] * 10

    res = directional_contingency_test(prev, nxt)

    assert res.table[1][0] == 0  # o10 (Up -> Down) = 0
    assert any(cell == 0 for row in res.table for cell in row)
    assert not np.isinf(res.odds_ratio)
    assert not np.isnan(res.odds_ratio)
    assert res.odds_ratio > 0.0
    assert res.odds_ratio_ci_lower is not None and res.odds_ratio_ci_upper is not None
    assert not np.isinf(res.odds_ratio_ci_upper)


def test_directional_contingency_zero_return_pairwise_exclusion() -> None:
    """Verify zero-return observations are excluded pairwise and n_zero is accurately recorded."""
    # 4 valid pairs, 3 pairs where either prev or next has 0.0 return
    prev = [1.0, -1.0, 0.0, 2.0, -3.0, 0.0, 4.0]
    nxt = [1.0, -1.0, 1.0, 0.0, -1.0, 0.0, 1.0]

    res = directional_contingency_test(prev, nxt)

    assert res.n_zero_excluded == 3  # Indices 2 (prev=0), 3 (nxt=0), 5 (both=0)
    assert res.sample_size_n == 4  # Indices 0, 1, 4, 6


# ==============================================================================
# 2. FAMILY B TRANSITION CALENDAR & REPETITION RULES
# ==============================================================================

def test_family_b_transition_calendar_adjacency() -> None:
    """Verify NY -> Asian cross-day transition requires strict D_{i+1} - D_i == 1 day.

    Excludes weekend gaps (Friday -> Monday) and midweek gaps (holiday).
    Intra-day transitions (Asian -> London, London -> NY) operate within date D.
    """
    def make_day_block(dt: date, op: float, cl: float) -> TradingDayBlock:
        a = SessionObservation(
            trading_date=dt, session_type=SessionType.ASIAN, dataset_id="TEST", symbol="TEST",
            timeframe="1M", bars_count=480, start_time=datetime(dt.year, dt.month, dt.day, 0, 0, tzinfo=UTC),
            end_time=datetime(dt.year, dt.month, dt.day, 7, 59, tzinfo=UTC),
            open_price=op, high_price=op + 10, low_price=op - 10, close_price=cl,
        )
        lon = SessionObservation(
            trading_date=dt, session_type=SessionType.LONDON, dataset_id="TEST", symbol="TEST",
            timeframe="1M", bars_count=480, start_time=datetime(dt.year, dt.month, dt.day, 8, 0, tzinfo=UTC),
            end_time=datetime(dt.year, dt.month, dt.day, 15, 59, tzinfo=UTC),
            open_price=op, high_price=op + 10, low_price=op - 10, close_price=cl,
        )
        ny = SessionObservation(
            trading_date=dt, session_type=SessionType.NEW_YORK, dataset_id="TEST", symbol="TEST",
            timeframe="1M", bars_count=480, start_time=datetime(dt.year, dt.month, dt.day, 16, 0, tzinfo=UTC),
            end_time=datetime(dt.year, dt.month, dt.day, 23, 59, tzinfo=UTC),
            open_price=op, high_price=op + 10, low_price=op - 10, close_price=cl,
        )
        return TradingDayBlock(trading_date=dt, asian=a, london=lon, new_york=ny)

    # Thursday (2024-01-04), Friday (2024-01-05), Monday (2024-01-08), Wednesday (2024-01-10)
    b_thu = make_day_block(date(2024, 1, 4), 100.0, 105.0)  # Up
    b_fri = make_day_block(date(2024, 1, 5), 105.0, 110.0)  # Up
    b_mon = make_day_block(date(2024, 1, 8), 110.0, 108.0)  # Down (weekend gap from Fri)
    b_wed = make_day_block(date(2024, 1, 10), 108.0, 102.0) # Down (midweek gap from Mon)

    blocks = [b_thu, b_fri, b_mon, b_wed]

    # Check extracted deltas directly
    x_deltas, y_deltas = FamilyBTransitionEngine.extract_session_deltas(blocks, "NY->Asia")
    assert len(x_deltas) == 1  # Only Thu -> Fri (consecutive 1 calendar day)
    assert len(y_deltas) == 1

    ny_to_a = FamilyBTransitionEngine.evaluate_transition("DS_TEST", "NY->Asia", blocks)

    # Only Thu -> Fri is a consecutive calendar step (delta = 1 day)
    # Fri -> Mon (delta = 3) is excluded
    # Mon -> Wed (delta = 2) is excluded
    # With n=1 pair, status is INSUFFICIENT_DATA (cannot compute 2x2 contingency test)
    assert ny_to_a.status == StatisticalResultStatus.INSUFFICIENT_DATA
    assert ny_to_a.sample_size_n == 1


def test_family_b_fixed_m_42_bh_fdr() -> None:
    """Verify Family B evaluates 42 units across 14 datasets with fixed M=42 BH FDR adjustment."""
    orchestrator = R001Orchestrator(bootstrap_iterations=10, random_seed=42)
    _, family_b_res, _, _ = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    assert family_b_res.total_tests == 42
    assert len(family_b_res.transitions) == 42
    assert family_b_res.q_star == 0.05

    # Verify each unit has exactly one primary p-value and valid fields
    for t in family_b_res.transitions:
        assert t.transition_name in ("Asia->London", "London->NY", "NY->Asia")
        assert 0.0 <= t.p_value_raw <= 1.0
        assert t.p_value_adjusted_bh is not None
        assert 0.0 <= t.p_value_adjusted_bh <= 1.0


# ==============================================================================
# 3. FAMILY C EXPLORATORY SENSITIVITY TESTS
# ==============================================================================

def test_family_c_firewall_and_no_breakout_fail_closed() -> None:
    """Verify Family C excludes p-values and handles NO_BREAKOUT as UNAVAILABLE (None)."""
    # 1. Check single session PBER returns None when no breakout occurs
    a_high = 2000.0
    a_low = 1990.0
    session_bars_no_breach = [
        {"timestamp": datetime(2024, 1, 1, 8, 0, tzinfo=UTC), "open": 1995.0, "high": 1998.0, "low": 1992.0, "close": 1996.0},
        {"timestamp": datetime(2024, 1, 1, 8, 1, tzinfo=UTC), "open": 1996.0, "high": 1999.0, "low": 1993.0, "close": 1997.0},
    ]

    pber = FamilyCSensitivityEngine.compute_single_session_pber_horizon(
        a_high, a_low, session_bars_no_breach, horizon_seconds=3600
    )
    # Must be None, NEVER 0.0
    assert pber is None

    # 2. Check full suite firewall
    orchestrator = R001Orchestrator(bootstrap_iterations=10, random_seed=42)
    _, _, family_c_res, _ = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    assert family_c_res.status == StatisticalResultStatus.VALID
    assert family_c_res.metadata.get("p_values_excluded") is True
    assert family_c_res.metadata.get("exploratory") is True
    assert family_c_res.metadata.get("firewall_status") == "EXPLORATORY_DESCRIPTIVE_ONLY"

    # Multi-horizon PBER results contain 1h and 4h
    for _d_id, pber_dict in family_c_res.pber_horizons.items():
        assert "1h" in pber_dict
        assert "4h" in pber_dict
        assert pber_dict["1h"]["horizon_seconds"] == 3600
        assert pber_dict["4h"]["horizon_seconds"] == 14400


def test_family_c_boundary_perturbation_shifts() -> None:
    """Verify boundary perturbations evaluate +-15m, +-30m, +-60m shifts on highest-res datasets."""
    # Synthetic bars over 2 days
    base = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    bars = []
    for m in range(2880):  # 2 days of 1M bars
        ts = base + timedelta(minutes=m)
        bars.append({
            "timestamp": ts,
            "open": 2000.0 + np.sin(m / 60.0),
            "high": 2001.0 + np.sin(m / 60.0),
            "low": 1999.0 + np.sin(m / 60.0),
            "close": 2000.5 + np.sin(m / 60.0),
            "volume": 100.0,
        })

    shifts = FamilyCSensitivityEngine.compute_boundary_perturbations_for_bars(
        symbol="XAUUSD", timeframe="1M", bars=bars
    )

    expected_shifts = ("-60m", "-30m", "-15m", "+15m", "+30m", "+60m")
    for es in expected_shifts:
        assert es in shifts
        assert "h1_asian_range_median" in shifts[es]
        assert "h4_london_breakout_rate" in shifts[es]


# ==============================================================================
# 4. ROBUSTNESS 4-GATE DISCRETE EVALUATION TESTS
# ==============================================================================

def test_robustness_discrete_4_gates_evaluations() -> None:
    """Verify discrete 4-gate evaluator strictly enforces pass/fail criteria."""
    orchestrator = R001Orchestrator(bootstrap_iterations=10, random_seed=42)
    study_res, family_b_res, family_c_res, robustness_res = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    assert robustness_res.status == StatisticalResultStatus.VALID
    assert robustness_res.verdict == "EVALUATED"
    assert len(robustness_res.hypothesis_evaluations) == 5

    valid_verdicts = (
        "STRONG EVIDENCE",
        "MODERATE EVIDENCE",
        "WEAK / EXPLORATORY",
        "NON-ROBUST",
        "NO EVIDENCE",
        "CONTRADICTED",
    )

    for h_id in ("H1", "H2", "H3", "H4", "H5"):
        assert h_id in robustness_res.hypothesis_evaluations
        h_eval = robustness_res.hypothesis_evaluations[h_id]

        # Verify Gate 1 (Symbol Concordance)
        assert "Symbol" in h_eval.gate_1_symbol.gate_name
        assert h_eval.gate_1_symbol.status in ("PASS", "FAIL", "NOT_EVALUABLE")

        # Verify Gate 2 (Timeframe Stability)
        assert "Timeframe" in h_eval.gate_2_timeframe.gate_name
        assert h_eval.gate_2_timeframe.status in ("PASS", "FAIL", "NOT_EVALUABLE")

        # Verify Gate 3 (Temporal Stability)
        assert "Temporal" in h_eval.gate_3_temporal.gate_name
        assert h_eval.gate_3_temporal.status in ("PASS", "FAIL", "NOT_EVALUABLE")

        # Verify Gate 4 (Volatility Regimes)
        assert "Volatility" in h_eval.gate_4_volatility.gate_name
        assert h_eval.gate_4_volatility.status in ("PASS", "FAIL", "NOT_EVALUABLE")

        # Verdict must follow Section 10 Decision Framework
        assert h_eval.decision_verdict in valid_verdicts


def test_family_b_bh_preserves_all_effect_fields() -> None:
    """Verify adjust_family_b_bh preserves all original effect, diagnostic, and metadata fields."""
    summary = FamilyBTransitionSummary(
        dataset_id="DS_TEST",
        transition_name="Asia->London",
        sample_size_n=50,
        statistic_value=12.34,
        p_value_raw=0.001,
        status=StatisticalResultStatus.VALID,
        odds_ratio=2.5,
        odds_ratio_ci_lower=1.2,
        odds_ratio_ci_upper=5.2,
        phi_coefficient=0.35,
        contingency_table=[[20, 5], [5, 20]],
        n_zero_excluded=3,
        test_used="PEARSON_YATES",
        metadata={"custom_diagnostic": "preserved_value"},
    )
    # Replicate across 42 units
    summaries = [summary.model_copy(update={"dataset_id": f"DS_{i}"}) for i in range(42)]
    res = adjust_family_b_bh(summaries, q_star=0.05, expected_m=42)

    assert res.total_tests == 42
    for item in res.transitions:
        assert item.odds_ratio == 2.5
        assert item.odds_ratio_ci_lower == 1.2
        assert item.odds_ratio_ci_upper == 5.2
        assert item.phi_coefficient == 0.35
        assert item.contingency_table == [[20, 5], [5, 20]]
        assert item.n_zero_excluded == 3
        assert item.test_used == "PEARSON_YATES"
        assert item.metadata == {"custom_diagnostic": "preserved_value"}
        assert item.status == StatisticalResultStatus.VALID
        assert item.p_value_adjusted_bh is not None
        assert item.is_significant_bh is True


def test_gate_2_proves_positive_test_statistics_cannot_indicate_effect_direction() -> None:
    """Prove that non-negative test statistics (chi-square/Q/W >= 0) cannot be used as effect direction."""
    def make_h1_dataset(ds_id: str, sym: str, tf: str, stat_val: float) -> R001DatasetResult:
        h1 = PrimaryHypothesisSummary(
            hypothesis_name="H1",
            dataset_id=ds_id,
            sample_size_n=100,
            statistic_value=stat_val,  # Positive omnibus statistic
            p_value_raw=0.001,
            status=StatisticalResultStatus.VALID,
            metadata={"kendalls_w": 0.20},  # Non-negative effect size, no signed direction
        )
        dummy_h = PrimaryHypothesisSummary(
            hypothesis_name="H2", dataset_id=ds_id, sample_size_n=100,
            statistic_value=1.0, p_value_raw=0.5, status=StatisticalResultStatus.VALID,
        )
        ref = DatasetReference(
            dataset_id=ds_id, symbol=sym, timeframe=tf, sha256="0" * 64,
            rows=100, start_timestamp="2024-01-01", end_timestamp="2024-01-10",
        )
        local_fam = R001LocalFamilyAResult(
            dataset_id=ds_id, alpha=0.01, hypotheses=[h1, dummy_h, dummy_h, dummy_h, dummy_h], significant_count=1
        )
        return R001DatasetResult(
            dataset_ref=ref, sample_size_trading_days=100,
            h1=h1, h2=dummy_h, h3=dummy_h, h4=dummy_h, h5=dummy_h,
            local_family_a=local_fam,
        )

    ds_1m = make_h1_dataset("DS_EURUSD_1M", "EURUSD", "1M", 15.5)
    ds_5m = make_h1_dataset("DS_EURUSD_5M", "EURUSD", "5M", 8.2)

    study_res = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z",
        total_datasets=2,
        dataset_results=[ds_1m, ds_5m],
        global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=1, hypotheses=[ds_1m.h1, ds_5m.h1]),
    )

    gate_2 = RobustnessEngine.evaluate_gate_2_timeframe("H1", study_res)
    # Must NOT pass just because statistic_value > 0!
    assert gate_2.status == "NOT_EVALUABLE"
    assert gate_2.passed is False
    assert gate_2.details["reason"] == "MISSING_SIGNED_EFFECT_METRIC"


def test_gate_2_fails_when_signed_effects_differ_across_timeframes() -> None:
    """Verify Gate 2 correctly FAILS when underlying signed effect directions disagree across timeframes."""
    def make_h5_dataset(ds_id: str, sym: str, tf: str, r_rb: float) -> R001DatasetResult:
        h5 = PrimaryHypothesisSummary(
            hypothesis_name="H5",
            dataset_id=ds_id,
            sample_size_n=100,
            statistic_value=12.0,  # Positive test statistic on both timeframes
            p_value_raw=0.001,
            status=StatisticalResultStatus.VALID,
            metadata={"rank_biserial_r": r_rb},  # Signed metric!
        )
        dummy_h = PrimaryHypothesisSummary(
            hypothesis_name="H1", dataset_id=ds_id, sample_size_n=100,
            statistic_value=1.0, p_value_raw=0.5, status=StatisticalResultStatus.VALID,
        )
        ref = DatasetReference(
            dataset_id=ds_id, symbol=sym, timeframe=tf, sha256="0" * 64,
            rows=100, start_timestamp="2024-01-01", end_timestamp="2024-01-10",
        )
        local_fam = R001LocalFamilyAResult(
            dataset_id=ds_id, alpha=0.01, hypotheses=[dummy_h, dummy_h, dummy_h, dummy_h, h5], significant_count=1
        )
        return R001DatasetResult(
            dataset_ref=ref, sample_size_trading_days=100,
            h1=dummy_h, h2=dummy_h, h3=dummy_h, h4=dummy_h, h5=h5,
            local_family_a=local_fam,
        )

    # For EURUSD: 1M is positive (+0.40), but 5M is negative (-0.35)
    ds_1m = make_h5_dataset("DS_EURUSD_1M", "EURUSD", "1M", 0.40)
    ds_5m = make_h5_dataset("DS_EURUSD_5M", "EURUSD", "5M", -0.35)

    study_res = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z",
        total_datasets=2,
        dataset_results=[ds_1m, ds_5m],
        global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=1, hypotheses=[ds_1m.h5, ds_5m.h5]),
    )

    gate_2 = RobustnessEngine.evaluate_gate_2_timeframe("H5", study_res)
    assert gate_2.status == "FAIL"
    assert gate_2.passed is False
    assert gate_2.details["preserved_symbols"] == 0
    assert gate_2.details["total_evaluable_symbols"] == 1


def test_gate_2_passes_when_signed_effects_concordant() -> None:
    """Verify Gate 2 PASSES when underlying signed effect directions agree across timeframes."""
    def make_h5_dataset(ds_id: str, sym: str, tf: str, r_rb: float) -> R001DatasetResult:
        h5 = PrimaryHypothesisSummary(
            hypothesis_name="H5",
            dataset_id=ds_id,
            sample_size_n=100,
            statistic_value=12.0,
            p_value_raw=0.001,
            status=StatisticalResultStatus.VALID,
            metadata={"rank_biserial_r": r_rb},
        )
        dummy_h = PrimaryHypothesisSummary(
            hypothesis_name="H1", dataset_id=ds_id, sample_size_n=100,
            statistic_value=1.0, p_value_raw=0.5, status=StatisticalResultStatus.VALID,
        )
        ref = DatasetReference(
            dataset_id=ds_id, symbol=sym, timeframe=tf, sha256="0" * 64,
            rows=100, start_timestamp="2024-01-01", end_timestamp="2024-01-10",
        )
        local_fam = R001LocalFamilyAResult(
            dataset_id=ds_id, alpha=0.01, hypotheses=[dummy_h, dummy_h, dummy_h, dummy_h, h5], significant_count=1
        )
        return R001DatasetResult(
            dataset_ref=ref, sample_size_trading_days=100,
            h1=dummy_h, h2=dummy_h, h3=dummy_h, h4=dummy_h, h5=h5,
            local_family_a=local_fam,
        )

    # Both EURUSD 1M and 5M are positive (+0.40 and +0.25)
    ds_1m = make_h5_dataset("DS_EURUSD_1M", "EURUSD", "1M", 0.40)
    ds_5m = make_h5_dataset("DS_EURUSD_5M", "EURUSD", "5M", 0.25)

    study_res = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z",
        total_datasets=2,
        dataset_results=[ds_1m, ds_5m],
        global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=1, hypotheses=[ds_1m.h5, ds_5m.h5]),
    )

    gate_2 = RobustnessEngine.evaluate_gate_2_timeframe("H5", study_res)
    assert gate_2.status == "PASS"
    assert gate_2.passed is True
    assert gate_2.details["preserved_symbols"] == 1
    assert gate_2.details["total_evaluable_symbols"] == 1


def test_gate_1_symbol_concordance_and_not_evaluable() -> None:
    """Verify Gate 1 enforces >= 3 of 4 symbols concordant and returns NOT_EVALUABLE if < 4 symbols."""
    def make_dataset(sym: str, r_rb: float) -> R001DatasetResult:
        h5 = PrimaryHypothesisSummary(
            hypothesis_name="H5", dataset_id=f"DS_{sym}", sample_size_n=100,
            statistic_value=5.0, p_value_raw=0.01, status=StatisticalResultStatus.VALID,
            metadata={"rank_biserial_r": r_rb},
        )
        dummy_h = PrimaryHypothesisSummary(
            hypothesis_name="H1", dataset_id=f"DS_{sym}", sample_size_n=100,
            statistic_value=1.0, p_value_raw=0.5, status=StatisticalResultStatus.VALID,
        )
        ref = DatasetReference(
            dataset_id=f"DS_{sym}", symbol=sym, timeframe="1H", sha256="0" * 64,
            rows=100, start_timestamp="2024-01-01", end_timestamp="2024-01-10",
        )
        local_fam = R001LocalFamilyAResult(
            dataset_id=f"DS_{sym}", alpha=0.01, hypotheses=[dummy_h, dummy_h, dummy_h, dummy_h, h5], significant_count=1
        )
        return R001DatasetResult(
            dataset_ref=ref, sample_size_trading_days=100,
            h1=dummy_h, h2=dummy_h, h3=dummy_h, h4=dummy_h, h5=h5,
            local_family_a=local_fam,
        )

    # 1. Test with 3 symbols: fewer than 4 candidate symbols -> NOT_EVALUABLE
    ds_3 = [make_dataset("XAUUSD", 0.5), make_dataset("EURUSD", 0.4), make_dataset("GBPUSD", 0.3)]
    study_3 = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z", total_datasets=3,
        dataset_results=ds_3, global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=3, hypotheses=[d.h5 for d in ds_3]),
    )
    g1_incomplete = RobustnessEngine.evaluate_gate_1_symbol("H5", study_3)
    assert g1_incomplete.status == "NOT_EVALUABLE"
    assert g1_incomplete.passed is False

    # 2. Test with 4 symbols, 3 positive, 1 negative -> PASS (concordance = 3 >= 3)
    ds_4_pass = ds_3 + [make_dataset("USDJPY", -0.2)]
    study_4_pass = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z", total_datasets=4,
        dataset_results=ds_4_pass, global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=4, hypotheses=[d.h5 for d in ds_4_pass]),
    )
    g1_pass = RobustnessEngine.evaluate_gate_1_symbol("H5", study_4_pass)
    assert g1_pass.status == "PASS"
    assert g1_pass.passed is True
    assert g1_pass.details["concordant_count"] == 3

    # 3. Test with 4 symbols, 2 positive, 2 negative -> FAIL (concordance = 2 < 3)
    ds_4_fail = [make_dataset("XAUUSD", 0.5), make_dataset("EURUSD", 0.4), make_dataset("GBPUSD", -0.3), make_dataset("USDJPY", -0.2)]
    study_4_fail = R001StudyResult(
        execution_timestamp_utc="2024-01-01T00:00:00Z", total_datasets=4,
        dataset_results=ds_4_fail, global_family_a=R001GlobalFamilyAResult(total_tests=70, significant_count=4, hypotheses=[d.h5 for d in ds_4_fail]),
    )
    g1_fail = RobustnessEngine.evaluate_gate_1_symbol("H5", study_4_fail)
    assert g1_fail.status == "FAIL"
    assert g1_fail.passed is False
    assert g1_fail.details["concordant_count"] == 2


def test_gate_3_and_gate_4_not_evaluable_on_empty_data() -> None:
    """Verify Gate 3 and Gate 4 return NOT_EVALUABLE when data is empty."""
    g3_empty = RobustnessEngine.evaluate_gate_3_temporal("H1", {})
    assert g3_empty.status == "NOT_EVALUABLE"
    assert g3_empty.passed is False

    g4_empty = RobustnessEngine.evaluate_gate_4_volatility("H1", {})
    assert g4_empty.status == "NOT_EVALUABLE"
    assert g4_empty.passed is False

