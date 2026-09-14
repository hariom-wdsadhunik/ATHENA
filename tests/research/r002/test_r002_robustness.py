"""Unit tests for ATHENA R002 4-Gate Robustness Framework (D-R002-08, D-R002-10, D-R002-11)."""

from datetime import date

import numpy as np

from athena.research.r002.models import (
    AlternativeType,
    ContrastType,
    DatasetAnalysisResult,
    GateStatus,
    HierarchyPattern,
    SessionTriplet,
    TestStatus,
    WilcoxonContrastResult,
)
from athena.research.r002.robustness import (
    evaluate_gate1_symbol_generalization,
    evaluate_gate2_timeframe_stability,
    evaluate_gate3_temporal_split,
    evaluate_gate4_regime_invariance,
)


def make_dataset_result(
    dataset_id: str,
    symbol: str,
    timeframe: str,
    l_a_sig: bool,
    l_a_r_rb: float,
    is_confirmatory: bool = True,
    status: TestStatus = TestStatus.SUCCESS,
) -> DatasetAnalysisResult:
    """Helper to mock DatasetAnalysisResult."""
    p_val = 0.0001 if l_a_sig else 0.05
    c_res = WilcoxonContrastResult(
        contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER,
        statistic=1000.0,
        p_value_raw=p_val,
        p_value_adj=p_val,
        rank_biserial_r=l_a_r_rb,
        median_diff=0.002,
        median_ratio=1.5,
        num_pairs=200,
        effective_pairs=200,
        zero_diff_count=0,
        status=status,
    )
    return DatasetAnalysisResult(
        dataset_id=dataset_id,
        symbol=symbol,
        timeframe=timeframe,
        is_confirmatory=is_confirmatory,
        num_raw_days=200,
        num_eligible_days=200,
        dropped_days_count=0,
        contrasts={ContrastType.LONDON_ASIAN: c_res},
        bca_cis={},
        percentile_cis={},
        hierarchy_pattern=HierarchyPattern.DUAL_PEAK_PARITY,
        hierarchy_interpretation="mock",
    )


def test_gate1_strict_pass():
    """Verify Gate 1 passes when all 4 symbols exhibit 100% concordance (D-R002-10)."""
    results = {
        "xau_1m": make_dataset_result("xau_1m", "XAUUSD", "1m", True, 0.45),
        "xau_5m": make_dataset_result("xau_5m", "XAUUSD", "5m", True, 0.42),
        "eur_1m": make_dataset_result("eur_1m", "EURUSD", "1m", True, 0.35),
        "eur_5m": make_dataset_result("eur_5m", "EURUSD", "5m", True, 0.32),
        "gbp_5m": make_dataset_result("gbp_5m", "GBPUSD", "5m", True, 0.38),
        "gbp_15m": make_dataset_result("gbp_15m", "GBPUSD", "15m", True, 0.36),
        "jpy_15m": make_dataset_result("jpy_15m", "USDJPY", "15m", True, 0.28),
        "jpy_1h": make_dataset_result("jpy_1h", "USDJPY", "1h", True, 0.25),
    }

    g1 = evaluate_gate1_symbol_generalization(results, alpha=0.01)
    assert g1.status == GateStatus.PASS
    assert g1.concordant_symbol_count == 4
    assert g1.evaluable_symbol_count == 4


def test_gate1_strict_fail_on_single_dissenting_timeframe():
    """Verify Gate 1 fails if a single timeframe within any symbol fails concordance."""
    results = {
        "xau_1m": make_dataset_result("xau_1m", "XAUUSD", "1m", True, 0.45),
        "xau_5m": make_dataset_result("xau_5m", "XAUUSD", "5m", False, -0.05),  # Dissenting!
        "eur_1m": make_dataset_result("eur_1m", "EURUSD", "1m", True, 0.35),
        "gbp_5m": make_dataset_result("gbp_5m", "GBPUSD", "5m", True, 0.38),
        "jpy_15m": make_dataset_result("jpy_15m", "USDJPY", "15m", True, 0.28),
    }

    g1 = evaluate_gate1_symbol_generalization(results, alpha=0.01)
    assert g1.status == GateStatus.FAIL
    assert g1.symbol_concordance["XAUUSD"] is False
    assert g1.concordant_symbol_count == 3


def test_gate1_not_evaluable_propagation():
    """Verify Gate 1 propagates NOT_EVALUABLE if any symbol has zero evaluable timeframes."""
    # USDJPY missing entirely
    results = {
        "xau_1m": make_dataset_result("xau_1m", "XAUUSD", "1m", True, 0.45),
        "eur_1m": make_dataset_result("eur_1m", "EURUSD", "1m", True, 0.35),
        "gbp_5m": make_dataset_result("gbp_5m", "GBPUSD", "5m", True, 0.38),
    }

    g1 = evaluate_gate1_symbol_generalization(results, alpha=0.01)
    assert g1.status == GateStatus.NOT_EVALUABLE
    assert "Incomplete symbol coverage" in g1.details


def test_gate2_per_symbol_native_denominators():
    """Verify Gate 2 evaluates concordance on strictly per-symbol native denominators (D-R002-11)."""
    results = {
        "xau_1m": make_dataset_result("xau_1m", "XAUUSD", "1m", True, 0.45),
        "xau_5m": make_dataset_result("xau_5m", "XAUUSD", "5m", True, 0.40),
        "xau_15m": make_dataset_result("xau_15m", "XAUUSD", "15m", True, 0.38),
        "xau_1h": make_dataset_result("xau_1h", "XAUUSD", "1h", True, 0.35),
        "eur_1m": make_dataset_result("eur_1m", "EURUSD", "1m", True, 0.30),
        "eur_5m": make_dataset_result("eur_5m", "EURUSD", "5m", True, 0.28),
        "gbp_5m": make_dataset_result("gbp_5m", "GBPUSD", "5m", True, 0.35),
        "gbp_15m": make_dataset_result("gbp_15m", "GBPUSD", "15m", True, 0.32),
        "gbp_1h": make_dataset_result("gbp_1h", "GBPUSD", "1h", True, 0.30),
        "jpy_15m": make_dataset_result("jpy_15m", "USDJPY", "15m", True, 0.25),
        "jpy_1h": make_dataset_result("jpy_1h", "USDJPY", "1h", True, 0.22),
    }

    g2 = evaluate_gate2_timeframe_stability(results, threshold=0.80)
    assert g2.status == GateStatus.PASS
    assert g2.timeframe_stability_by_symbol["XAUUSD"] == 1.0  # 4/4
    assert g2.timeframe_stability_by_symbol["EURUSD"] == 1.0  # 2/2
    assert g2.timeframe_stability_by_symbol["GBPUSD"] == 1.0  # 3/3
    assert g2.timeframe_stability_by_symbol["USDJPY"] == 1.0  # 2/2


def test_gate3_temporal_split():
    """Verify Gate 3 50/50 chronological split evaluation (D-R002-08)."""
    rng = np.random.default_rng(42)
    triplets = []
    # 200 trading days
    for _ in range(200):
        # London > Asian consistently
        a_nsr = float(rng.uniform(0.005, 0.010))
        l_nsr = float(rng.uniform(0.012, 0.020))
        ny_nsr = float(rng.uniform(0.010, 0.018))
        triplets.append(SessionTriplet(
            trading_date=date(2025, 1, 1),
            asian_nsr=a_nsr,
            london_nsr=l_nsr,
            ny_nsr=ny_nsr,
        ))

    g3 = evaluate_gate3_temporal_split(triplets, operational_floor=50, alpha=0.01)
    assert g3.status == GateStatus.PASS
    assert g3.era1_summary["num_pairs"] == 100
    assert g3.era2_summary["num_pairs"] == 100
    assert g3.era1_summary["r_rb"] > 0.0
    assert g3.era2_summary["r_rb"] > 0.0


def test_gate4_regime_invariance():
    """Verify Gate 4 Lag-1 ATR tercile invariance evaluation."""
    rng = np.random.default_rng(42)
    triplets = []
    daily_atr = []
    for _ in range(150):
        a_nsr = float(rng.uniform(0.005, 0.010))
        l_nsr = float(rng.uniform(0.012, 0.020))
        ny_nsr = float(rng.uniform(0.010, 0.018))
        triplets.append(SessionTriplet(
            trading_date=date(2025, 1, 1),
            asian_nsr=a_nsr,
            london_nsr=l_nsr,
            ny_nsr=ny_nsr,
        ))
        daily_atr.append(float(rng.uniform(10.0, 50.0)))

    g4 = evaluate_gate4_regime_invariance(triplets, daily_atr=np.array(daily_atr), operational_floor=30)
    assert g4.status == GateStatus.PASS
    assert "r_rb > 0 across all 3 macro volatility terciles" in g4.details
