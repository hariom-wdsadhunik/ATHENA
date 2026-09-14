"""4-Gate Discrete Robustness Framework for ATHENA R002.

Enforces:
  - D-R002-10: Gate 1 Strict Symbol Generalization across 4/4 symbols (100% concordance).
    Fail-closed: Missing/unevaluable symbols propagate NOT_EVALUABLE.
  - D-R002-11: Gate 2 Timeframe Stability evaluated per-symbol against native timeframes.
  - D-R002-08: Gate 3 50/50 chronological post-filter temporal split.
  - Gate 4: Macro Volatility Regime Invariance across Lag-1 ATR(14) terciles.
"""

from typing import Any

import numpy as np

from athena.research.r002.models import (
    AlternativeType,
    ContrastType,
    DatasetAnalysisResult,
    Gate1Result,
    Gate2Result,
    Gate3Result,
    Gate4Result,
    GateStatus,
    SessionTriplet,
    TestStatus,
)
from athena.research.r002.stats import paired_wilcoxon_signed_rank


def evaluate_gate1_symbol_generalization(
    dataset_results: dict[str, DatasetAnalysisResult],
    target_symbols: tuple[str, ...] = ("XAUUSD", "EURUSD", "GBPUSD", "USDJPY"),
    alpha: float = 0.01,
) -> Gate1Result:
    """Evaluate Robustness Gate 1: Cross-Asset Symbol Generalization (D-R002-10).

    Strict Rule: Gate 1 is intentionally stringent. A symbol is concordant if and only if
    100% of its evaluable confirmatory native timeframes exhibit r_rb > 0 and p_adj < alpha
    for the primary Western dominance contrast (London > Asian).
    Gate 1 passes only when all 4 target symbols are concordant.

    Args:
        dataset_results: Map of dataset ID to individual analysis result.
        target_symbols: Required symbols for full market coverage.
        alpha: Adjusted significance threshold (default 0.01).

    Returns:
        Gate1Result with pass/fail/not_evaluable verdict.
    """
    symbol_concordance: dict[str, bool | None] = {}

    for sym in target_symbols:
        # Collect all confirmatory datasets for this symbol
        conf_datasets = [
            res for res in dataset_results.values()
            if res.symbol.upper() == sym.upper() and res.is_confirmatory
        ]

        if not conf_datasets:
            # Symbol has zero confirmatory datasets
            symbol_concordance[sym] = None
            continue

        # Check if all timeframes for this symbol are concordant
        all_evaluable = True
        all_concordant = True

        for ds in conf_datasets:
            l_a = ds.contrasts.get(ContrastType.LONDON_ASIAN)
            if l_a is None or l_a.status != TestStatus.SUCCESS:
                all_evaluable = False
                break
            if not (l_a.p_value_adj < alpha and l_a.rank_biserial_r > 0.0):
                all_concordant = False

        if not all_evaluable:
            symbol_concordance[sym] = None
        else:
            symbol_concordance[sym] = all_concordant

    evaluable_symbols = [s for s, status in symbol_concordance.items() if status is not None]
    concordant_symbols = [s for s, status in symbol_concordance.items() if status is True]

    # Fail-closed rule (D-R002-10): If any symbol is NOT_EVALUABLE, Gate 1 becomes NOT_EVALUABLE
    if len(evaluable_symbols) < len(target_symbols):
        return Gate1Result(
            status=GateStatus.NOT_EVALUABLE,
            symbol_concordance=symbol_concordance,
            concordant_symbol_count=len(concordant_symbols),
            evaluable_symbol_count=len(evaluable_symbols),
            details=(
                f"Gate 1 NOT_EVALUABLE: Incomplete symbol coverage ({len(evaluable_symbols)}/{len(target_symbols)} "
                f"symbols evaluable). Missing/unevaluable: "
                f"{[s for s in target_symbols if s not in evaluable_symbols]}."
            ),
        )

    all_passed = len(concordant_symbols) == len(target_symbols)
    gate_status = GateStatus.PASS if all_passed else GateStatus.FAIL
    details = (
        f"Gate 1 {gate_status.value}: {len(concordant_symbols)}/{len(target_symbols)} symbols demonstrated "
        f"100% directional concordance across all confirmatory timeframes at alpha={alpha}."
    )

    return Gate1Result(
        status=gate_status,
        symbol_concordance=symbol_concordance,
        concordant_symbol_count=len(concordant_symbols),
        evaluable_symbol_count=len(evaluable_symbols),
        details=details,
    )


def evaluate_gate2_timeframe_stability(
    dataset_results: dict[str, DatasetAnalysisResult],
    target_symbols: tuple[str, ...] = ("XAUUSD", "EURUSD", "GBPUSD", "USDJPY"),
    threshold: float = 0.80,
) -> Gate2Result:
    """Evaluate Robustness Gate 2: Multi-Resolution Timeframe Stability (D-R002-11).

    Evaluates concordance on a strictly per-symbol native basis (K_s in {2, 3, 4}).
    Concordant: r_rb > 0 for London > Asian.
    Passing rule: Concordance ratio >= threshold for every evaluable symbol.

    Args:
        dataset_results: Map of dataset ID to analysis result.
        target_symbols: Required symbols.
        threshold: Concordance fraction threshold (default 0.80).

    Returns:
        Gate2Result with per-symbol stability scores and overall verdict.
    """
    stability_map: dict[str, float | None] = {}

    for sym in target_symbols:
        conf_datasets = [
            res for res in dataset_results.values()
            if res.symbol.upper() == sym.upper() and res.is_confirmatory
        ]

        if not conf_datasets:
            stability_map[sym] = None
            continue

        evaluable_count = 0
        concordant_count = 0

        for ds in conf_datasets:
            l_a = ds.contrasts.get(ContrastType.LONDON_ASIAN)
            if l_a is not None and l_a.status == TestStatus.SUCCESS:
                evaluable_count += 1
                if l_a.rank_biserial_r > 0.0:
                    concordant_count += 1

        if evaluable_count < 2:
            stability_map[sym] = None
        else:
            stability_map[sym] = float(concordant_count / evaluable_count)

    evaluable_symbols = [s for s, ratio in stability_map.items() if ratio is not None]
    if len(evaluable_symbols) < len(target_symbols):
        return Gate2Result(
            status=GateStatus.NOT_EVALUABLE,
            timeframe_stability_by_symbol=stability_map,
            details=(
                f"Gate 2 NOT_EVALUABLE: Insufficient timeframe evaluability ({len(evaluable_symbols)}/{len(target_symbols)} "
                "symbols have >= 2 evaluable timeframes)."
            ),
        )

    all_meet_threshold = all(ratio >= threshold for ratio in stability_map.values() if ratio is not None)
    gate_status = GateStatus.PASS if all_meet_threshold else GateStatus.FAIL

    details_parts = [f"{sym}: {ratio * 100:.1f}%" for sym, ratio in stability_map.items() if ratio is not None]
    details = f"Gate 2 {gate_status.value} (threshold {threshold * 100:.0f}%): " + ", ".join(details_parts)

    return Gate2Result(
        status=gate_status,
        timeframe_stability_by_symbol=stability_map,
        details=details,
    )


def evaluate_gate3_temporal_split(
    triplets: list[SessionTriplet],
    operational_floor: int = 50,
    alpha: float = 0.01,
) -> Gate3Result:
    """Evaluate Robustness Gate 3: 50/50 Chronological Post-Filter Temporal Split (D-R002-08).

    Partitions valid matched triplets chronologically into Era 1 (historical) and Era 2 (contemporary).
    Gate 3 passes if London > Asian exhibits r_rb > 0 and p < alpha in both independent eras.

    Args:
        triplets: Chronologically sorted valid SessionTriplet list.
        operational_floor: Minimum pairs per era (default 50).
        alpha: Significance threshold (default 0.01).

    Returns:
        Gate3Result.
    """
    n = len(triplets)
    if n < operational_floor * 2:
        return Gate3Result(
            status=GateStatus.NOT_EVALUABLE,
            era1_summary={},
            era2_summary={},
            details=f"Gate 3 NOT_EVALUABLE: Total valid triplets n={n} below required 2*floor ({operational_floor * 2}).",
        )

    split_idx = n // 2
    era1_triplets = triplets[:split_idx]
    era2_triplets = triplets[split_idx:]

    # Extract London and Asian NSR vectors
    era1_l = np.array([t.london_nsr for t in era1_triplets], dtype=np.float64)
    era1_a = np.array([t.asian_nsr for t in era1_triplets], dtype=np.float64)

    era2_l = np.array([t.london_nsr for t in era2_triplets], dtype=np.float64)
    era2_a = np.array([t.asian_nsr for t in era2_triplets], dtype=np.float64)

    res1 = paired_wilcoxon_signed_rank(
        era1_l, era1_a, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=operational_floor
    )
    res2 = paired_wilcoxon_signed_rank(
        era2_l, era2_a, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=operational_floor
    )

    era1_summary: dict[str, Any] = {
        "num_pairs": len(era1_triplets),
        "r_rb": res1.rank_biserial_r,
        "p_value": res1.p_value_raw,
        "status": res1.status.value,
    }
    era2_summary: dict[str, Any] = {
        "num_pairs": len(era2_triplets),
        "r_rb": res2.rank_biserial_r,
        "p_value": res2.p_value_raw,
        "status": res2.status.value,
    }

    if res1.status != TestStatus.SUCCESS or res2.status != TestStatus.SUCCESS:
        return Gate3Result(
            status=GateStatus.NOT_EVALUABLE,
            era1_summary=era1_summary,
            era2_summary=era2_summary,
            details="Gate 3 NOT_EVALUABLE: One or both eras failed operational validity floor.",
        )

    era1_pass = res1.rank_biserial_r > 0.0 and res1.p_value_raw < alpha
    era2_pass = res2.rank_biserial_r > 0.0 and res2.p_value_raw < alpha

    gate_status = GateStatus.PASS if (era1_pass and era2_pass) else GateStatus.FAIL
    details = (
        f"Gate 3 {gate_status.value}: Era 1 (n={len(era1_triplets)}, r_rb={res1.rank_biserial_r:+.3f}, p={res1.p_value_raw:.2e}) "
        f"and Era 2 (n={len(era2_triplets)}, r_rb={res2.rank_biserial_r:+.3f}, p={res2.p_value_raw:.2e}) at alpha={alpha}."
    )

    return Gate3Result(
        status=gate_status,
        era1_summary=era1_summary,
        era2_summary=era2_summary,
        details=details,
    )


def evaluate_gate4_regime_invariance(
    triplets: list[SessionTriplet],
    daily_atr: np.ndarray,
    operational_floor: int = 30,
) -> Gate4Result:
    """Evaluate Robustness Gate 4: Macro Volatility Regime Invariance across Lag-1 ATR Terciles.

    Partitions valid trading days into Low, Medium, and High volatility terciles based on Lag-1 ATR.
    Gate 4 passes if London > Asian exhibits r_rb > 0 across all three terciles.

    Args:
        triplets: Valid SessionTriplet list of length N.
        daily_atr: Lag-1 ATR array of length N (strictly causal, zero lookahead).
        operational_floor: Minimum pairs per tercile (default 30).

    Returns:
        Gate4Result.
    """
    n = len(triplets)
    if n != len(daily_atr) or n < operational_floor * 3:
        return Gate4Result(
            status=GateStatus.NOT_EVALUABLE,
            tercile_summaries={},
            details=f"Gate 4 NOT_EVALUABLE: Insufficient observations (n={n}, required {operational_floor * 3}).",
        )

    t1_thresh = float(np.percentile(daily_atr, 33.333))
    t2_thresh = float(np.percentile(daily_atr, 66.667))

    t1_mask = daily_atr <= t1_thresh
    t2_mask = (daily_atr > t1_thresh) & (daily_atr <= t2_thresh)
    t3_mask = daily_atr > t2_thresh

    masks = {"low": t1_mask, "medium": t2_mask, "high": t3_mask}
    tercile_summaries: dict[str, Any] = {}

    all_concordant = True
    all_evaluable = True

    for name, mask in masks.items():
        sub_triplets = [t for i, t in enumerate(triplets) if mask[i]]
        if len(sub_triplets) < operational_floor:
            all_evaluable = False
            tercile_summaries[name] = {"count": len(sub_triplets), "status": "INSUFFICIENT_DATA"}
            continue

        l_arr = np.array([t.london_nsr for t in sub_triplets], dtype=np.float64)
        a_arr = np.array([t.asian_nsr for t in sub_triplets], dtype=np.float64)

        res = paired_wilcoxon_signed_rank(
            l_arr, a_arr, contrast=ContrastType.LONDON_ASIAN,
            alternative=AlternativeType.GREATER, operational_floor=operational_floor
        )

        tercile_summaries[name] = {
            "count": len(sub_triplets),
            "r_rb": res.rank_biserial_r,
            "p_value": res.p_value_raw,
            "status": res.status.value,
        }

        if res.status != TestStatus.SUCCESS:
            all_evaluable = False
        elif res.rank_biserial_r <= 0.0:
            all_concordant = False

    if not all_evaluable:
        return Gate4Result(
            status=GateStatus.NOT_EVALUABLE,
            tercile_summaries=tercile_summaries,
            details="Gate 4 NOT_EVALUABLE: One or more volatility terciles had insufficient observations.",
        )

    gate_status = GateStatus.PASS if all_concordant else GateStatus.FAIL
    details = f"Gate 4 {gate_status.value}: r_rb > 0 across all 3 macro volatility terciles."

    return Gate4Result(
        status=gate_status,
        tercile_summaries=tercile_summaries,
        details=details,
    )
