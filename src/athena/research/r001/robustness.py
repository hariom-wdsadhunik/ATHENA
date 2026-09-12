"""Discrete 4-Gate Robustness Evaluation Engine for ATHENA R001.

Implements ratified Robustness methodology:
  - R-DEC-01: Dataset-relative temporal half-split (first 50% vs second 50% of sorted trading days).
  - R-DEC-02: Discrete 4-gate architecture evaluated independently per primary hypothesis H1..H5.
  - Zero continuous/percentage/radar scoring.
  - Gate 1: Cross-Symbol Generalization (concordant on >= 3 of 4 symbols: XAUUSD, EURUSD, GBPUSD, USDJPY).
  - Gate 2: Timeframe Scale Stability (rank order/direction preserved across applicable timeframes).
  - Gate 3: Temporal Stability (sign preserved and magnitude within +/-25% across >= 75% of applicable datasets).
  - Gate 4: Volatility Regime Stability (Wilder ATR(14) with lag-1 classification and empirical terciles; sign preserved across >= 75% of datasets).
  - Section 10 Decision Framework synthesis (STRONG, MODERATE, WEAK/EXPLORATORY, NO EVIDENCE, CONTRADICTED, NON-ROBUST).
"""

import math
from collections.abc import Sequence
from datetime import date
from typing import Any

import numpy as np

from athena.research.r001.models import (
    HypothesisRobustnessResult,
    PrimaryHypothesisSummary,
    R001StudyResult,
    RobustnessGateResult,
    RobustnessMatrix,
    StatisticalResultStatus,
    TradingDayBlock,
)


class RobustnessEngine:
    """Engine for evaluating the discrete 4-gate robustness framework."""

    CANDIDATE_SYMBOLS = ("XAUUSD", "EURUSD", "GBPUSD", "USDJPY")
    HYPOTHESIS_NAMES = ("H1", "H2", "H3", "H4", "H5")

    @classmethod
    def _extract_signed_effect(
        cls,
        h_summary: PrimaryHypothesisSummary | None,
    ) -> float | None:
        """Extract underlying signed effect metric from PrimaryHypothesisSummary.

        Rules:
        - NEVER use omnibus test statistics (Friedman chi-square, Cochran Q, Wilcoxon W)
          as effect direction, because they are non-negative (>= 0) and non-directional.
        - Check metadata for ratified signed effect metrics:
          * rank_biserial_r (for H5: [-1.0, 1.0])
          * signed_effect (if explicit signed effect exposed)
        - If no valid signed effect metric is exposed, return None.
        """
        if h_summary is None or h_summary.status != StatisticalResultStatus.VALID:
            return None

        # H5: Rank-biserial correlation is a ratified signed effect metric in [-1.0, 1.0]
        if "rank_biserial_r" in h_summary.metadata:
            val = float(h_summary.metadata["rank_biserial_r"])
            if math.isfinite(val):
                return val

        if "signed_effect" in h_summary.metadata:
            val = float(h_summary.metadata["signed_effect"])
            if math.isfinite(val):
                return val

        return None

    @classmethod
    def evaluate_gate_1_symbol(
        cls,
        hypothesis_name: str,
        study_result: R001StudyResult,
    ) -> RobustnessGateResult:
        """Gate 1: Symbol Generalization across XAUUSD, EURUSD, GBPUSD, USDJPY.

        Pass criterion: effect direction concordant across >= 3 of 4 symbols (R-GATE-01).
        Uses underlying signed effect metric. Never uses non-directional omnibus test statistics.
        If fewer than 4 symbols are evaluable with a valid signed effect, returns NOT_EVALUABLE.
        """
        symbol_effects: dict[str, list[float]] = {s: [] for s in cls.CANDIDATE_SYMBOLS}

        for ds_res in study_result.dataset_results:
            sym = ds_res.dataset_ref.symbol.upper()
            if sym not in symbol_effects:
                continue

            h_summary = getattr(ds_res, hypothesis_name.lower(), None)
            if h_summary is None or h_summary.status != StatisticalResultStatus.VALID:
                continue

            effect = cls._extract_signed_effect(h_summary)
            if effect is not None:
                symbol_effects[sym].append(effect)

        available_symbols = [s for s, vals in symbol_effects.items() if len(vals) > 0]

        if len(available_symbols) < 4:
            return RobustnessGateResult(
                gate_name="Gate 1: Symbol Generalization",
                status="NOT_EVALUABLE",
                passed=False,
                details={"available_symbols": available_symbols, "required_symbols": list(cls.CANDIDATE_SYMBOLS)},
                evidence_summary=f"Fewer than 4 candidate symbols evaluable with signed effect for {hypothesis_name} (found {len(available_symbols)}/4).",
            )

        # Determine dominant direction per symbol
        symbol_signs: dict[str, int] = {}
        for s in cls.CANDIDATE_SYMBOLS:
            med_val = float(np.median(symbol_effects[s]))
            symbol_signs[s] = 1 if med_val > 0 else (-1 if med_val < 0 else 0)

        pos_count = sum(1 for sign in symbol_signs.values() if sign > 0)
        neg_count = sum(1 for sign in symbol_signs.values() if sign < 0)
        max_concordant = max(pos_count, neg_count)

        passed = max_concordant >= 3
        status = "PASS" if passed else "FAIL"

        return RobustnessGateResult(
            gate_name="Gate 1: Symbol Generalization",
            status=status,
            passed=passed,
            details={
                "symbol_signs": symbol_signs,
                "concordant_count": max_concordant,
                "required_concordance": 3,
            },
            evidence_summary=f"Effect direction concordant on {max_concordant}/4 symbols (threshold >= 3).",
        )

    @classmethod
    def evaluate_gate_2_timeframe(
        cls,
        hypothesis_name: str,
        study_result: R001StudyResult,
    ) -> RobustnessGateResult:
        """Gate 2: Timeframe Scale Stability across available native timeframes.

        Pass criterion: direction of underlying signed effect preserved across applicable timeframes (R-GATE-02).
        Test statistics such as Friedman chi-square, Cochran Q, and Wilcoxon W do not encode
        direction and MUST NOT be used.
        If the underlying signed metric is not exposed for a hypothesis, returns NOT_EVALUABLE.
        """
        # Group dataset results by symbol
        datasets_by_symbol: dict[str, list[Any]] = {}
        for ds in study_result.dataset_results:
            sym = ds.dataset_ref.symbol.upper()
            datasets_by_symbol.setdefault(sym, []).append(ds)

        symbols_with_multi_tf = [sym for sym, d_list in datasets_by_symbol.items() if len(d_list) > 1]

        if not symbols_with_multi_tf:
            return RobustnessGateResult(
                gate_name="Gate 2: Timeframe Scale Stability",
                status="NOT_EVALUABLE",
                passed=False,
                details={"multi_tf_symbols_count": 0},
                evidence_summary="No symbols with multiple native timeframes found in study results.",
            )

        # Check directional preservation across timeframes for each multi-tf symbol
        preserved_symbols = 0
        total_evaluable_symbols = 0
        unsupported_count = 0
        symbol_details: dict[str, Any] = {}

        for sym in symbols_with_multi_tf:
            d_list = datasets_by_symbol[sym]
            signed_effects: list[float] = []
            for ds in d_list:
                h_summary = getattr(ds, hypothesis_name.lower(), None)
                effect = cls._extract_signed_effect(h_summary)
                if effect is not None:
                    signed_effects.append(effect)
                elif h_summary and h_summary.status == StatisticalResultStatus.VALID:
                    unsupported_count += 1

            if len(signed_effects) > 1:
                total_evaluable_symbols += 1
                signs = [1 if s > 0 else (-1 if s < 0 else 0) for s in signed_effects]
                is_concordant = all(s == signs[0] for s in signs) and signs[0] != 0
                if is_concordant:
                    preserved_symbols += 1
                symbol_details[sym] = {
                    "signed_effects": signed_effects,
                    "signs": signs,
                    "concordant": is_concordant,
                }

        if total_evaluable_symbols == 0:
            return RobustnessGateResult(
                gate_name="Gate 2: Timeframe Scale Stability",
                status="NOT_EVALUABLE",
                passed=False,
                details={
                    "evaluable_symbols": 0,
                    "hypothesis_name": hypothesis_name,
                    "unsupported_datasets": unsupported_count,
                    "reason": "MISSING_SIGNED_EFFECT_METRIC",
                },
                evidence_summary=(
                    f"Hypothesis {hypothesis_name} result interface does not expose a valid signed "
                    f"effect metric. Omnibus test statistics are non-directional and cannot be used."
                ),
            )

        passed = preserved_symbols == total_evaluable_symbols
        status = "PASS" if passed else "FAIL"

        return RobustnessGateResult(
            gate_name="Gate 2: Timeframe Scale Stability",
            status=status,
            passed=passed,
            details={
                "preserved_symbols": preserved_symbols,
                "total_evaluable_symbols": total_evaluable_symbols,
                "symbol_details": symbol_details,
            },
            evidence_summary=f"Effect scale/direction preserved across timeframes for {preserved_symbols}/{total_evaluable_symbols} symbols.",
        )

    @classmethod
    def evaluate_gate_3_temporal(
        cls,
        hypothesis_name: str,
        blocks_map: dict[str, list[TradingDayBlock]],
    ) -> RobustnessGateResult:
        """Gate 3: Temporal Stability via Dataset-Relative Half-Split (first 50% vs second 50%).

        Pass criterion: Sign preserved and magnitude change within +/-25% across >= 75% of applicable datasets.
        """
        passing_datasets = 0
        evaluable_datasets = 0
        dataset_details: dict[str, Any] = {}

        for d_id, blocks in blocks_map.items():
            valid_blocks = [b for b in blocks if b.has_all_sessions]
            if len(valid_blocks) < 4:
                continue

            sorted_blocks = sorted(valid_blocks, key=lambda b: b.trading_date)
            mid = len(sorted_blocks) // 2
            sub1 = sorted_blocks[:mid]
            sub2 = sorted_blocks[mid:]

            # Compute proxy metric for hypothesis on sub1 and sub2
            theta1 = cls._compute_hypothesis_effect(hypothesis_name, sub1)
            theta2 = cls._compute_hypothesis_effect(hypothesis_name, sub2)

            if theta1 is None or theta2 is None or theta1 == 0.0:
                continue

            evaluable_datasets += 1
            same_sign = (theta1 > 0 and theta2 > 0) or (theta1 < 0 and theta2 < 0)
            mag_diff = abs(theta2 - theta1) / abs(theta1)
            mag_pass = mag_diff <= 0.25

            ds_passed = same_sign and mag_pass
            if ds_passed:
                passing_datasets += 1

            dataset_details[d_id] = {
                "theta_sub1": theta1,
                "theta_sub2": theta2,
                "same_sign": same_sign,
                "mag_diff_ratio": mag_diff,
                "passed": ds_passed,
            }

        total_applicable = len(blocks_map)
        if total_applicable == 0 or evaluable_datasets == 0:
            return RobustnessGateResult(
                gate_name="Gate 3: Temporal Stability",
                status="NOT_EVALUABLE",
                passed=False,
                details={"evaluable_datasets": 0, "applicable_datasets": total_applicable},
                evidence_summary="Insufficient trading days to evaluate dataset-relative temporal half-splits.",
            )

        pass_rate = passing_datasets / total_applicable
        passed = pass_rate >= 0.75 and passing_datasets > 0
        status = "PASS" if passed else "FAIL"

        return RobustnessGateResult(
            gate_name="Gate 3: Temporal Stability",
            status=status,
            passed=passed,
            details={
                "passing_datasets": passing_datasets,
                "evaluable_datasets": evaluable_datasets,
                "applicable_datasets": total_applicable,
                "pass_rate": pass_rate,
                "dataset_details": dataset_details,
            },
            evidence_summary=f"Sub-period sign and magnitude (+/-25%) preserved on {passing_datasets}/{total_applicable} ({pass_rate:.1%}) applicable datasets (threshold >= 75%).",
        )

    @classmethod
    def compute_daily_atr_series(
        cls,
        sorted_blocks: Sequence[TradingDayBlock],
        period: int = 14,
    ) -> list[tuple[date, float]]:
        """Compute Wilder ATR daily series from sorted TradingDayBlock list.

        - Daily True Range: max(H - L, |H - prev_C|, |L - prev_C|)
        - Warmup: first period days excluded from regime segmentation
        - ATR_14 initial value: mean of first period TRs
        - Subsequent: ATR_t = (ATR_{t-1} * (period - 1) + TR_t) / period
        """
        if len(sorted_blocks) < period:
            return []

        daily_trs: list[float] = []
        trading_dates: list[date] = []

        for i, b in enumerate(sorted_blocks):
            if not b.asian or not b.london or not b.new_york:
                continue
            day_high = max(float(b.asian.high_price), float(b.london.high_price), float(b.new_york.high_price))
            day_low = min(float(b.asian.low_price), float(b.london.low_price), float(b.new_york.low_price))

            if i == 0:
                tr = day_high - day_low
            else:
                prev_b = sorted_blocks[i - 1]
                if prev_b.new_york:
                    prev_close = float(prev_b.new_york.close_price)
                    tr = max(day_high - day_low, abs(day_high - prev_close), abs(day_low - prev_close))
                else:
                    tr = day_high - day_low

            daily_trs.append(tr)
            trading_dates.append(b.trading_date)

        if len(daily_trs) < period:
            return []

        atr_series: list[tuple[date, float]] = []
        curr_atr = float(np.mean(daily_trs[:period]))
        atr_series.append((trading_dates[period - 1], curr_atr))

        for k in range(period, len(daily_trs)):
            curr_atr = (curr_atr * (period - 1) + daily_trs[k]) / float(period)
            atr_series.append((trading_dates[k], curr_atr))

        return atr_series

    @classmethod
    def evaluate_gate_4_volatility(
        cls,
        hypothesis_name: str,
        blocks_map: dict[str, list[TradingDayBlock]],
    ) -> RobustnessGateResult:
        """Gate 4: Volatility Regime Stability via ATR(14) Lag-1 Terciles.

        Pass criterion: Effect sign preserved between Bottom 33% and Top 33% volatility regimes across >= 75% of applicable datasets.
        """
        passing_datasets = 0
        evaluable_datasets = 0
        dataset_details: dict[str, Any] = {}

        for d_id, blocks in blocks_map.items():
            valid_blocks = [b for b in blocks if b.has_all_sessions]
            if len(valid_blocks) < 20:
                continue

            sorted_blocks = sorted(valid_blocks, key=lambda b: b.trading_date)
            trading_dates = [b.trading_date for b in sorted_blocks]

            # Compute daily ATR series on sorted blocks
            atr_series = cls.compute_daily_atr_series(sorted_blocks, period=14)
            if len(atr_series) < 6:
                continue

            atr_by_date = dict(atr_series)

            # Map day D to ATR(D-1)
            lagged_atrs: list[float] = []
            evaluable_indices: list[int] = []
            for idx in range(1, len(trading_dates)):
                d_prev = trading_dates[idx - 1]
                if d_prev in atr_by_date:
                    lagged_atrs.append(atr_by_date[d_prev])
                    evaluable_indices.append(idx)

            if len(lagged_atrs) < 6:
                continue

            p33 = float(np.percentile(lagged_atrs, 33.33))
            p66 = float(np.percentile(lagged_atrs, 66.67))

            low_blocks = [sorted_blocks[evaluable_indices[idx]] for idx, a in enumerate(lagged_atrs) if a <= p33]
            high_blocks = [sorted_blocks[evaluable_indices[idx]] for idx, a in enumerate(lagged_atrs) if a >= p66]

            if len(low_blocks) < 2 or len(high_blocks) < 2:
                continue

            theta_low = cls._compute_hypothesis_effect(hypothesis_name, low_blocks)
            theta_high = cls._compute_hypothesis_effect(hypothesis_name, high_blocks)

            if theta_low is None or theta_high is None:
                continue

            evaluable_datasets += 1
            same_sign = (theta_low > 0 and theta_high > 0) or (theta_low < 0 and theta_high < 0)

            if same_sign:
                passing_datasets += 1

            dataset_details[d_id] = {
                "theta_low": theta_low,
                "theta_high": theta_high,
                "same_sign": same_sign,
            }

        total_applicable = len(blocks_map)
        if total_applicable == 0 or evaluable_datasets == 0:
            return RobustnessGateResult(
                gate_name="Gate 4: Volatility Regime Stability",
                status="NOT_EVALUABLE",
                passed=False,
                details={"evaluable_datasets": 0, "applicable_datasets": total_applicable},
                evidence_summary="Insufficient trading days with 14-day warmup to evaluate ATR tercile regimes.",
            )

        pass_rate = passing_datasets / total_applicable
        passed = pass_rate >= 0.75 and passing_datasets > 0
        status = "PASS" if passed else "FAIL"

        return RobustnessGateResult(
            gate_name="Gate 4: Volatility Regime Stability",
            status=status,
            passed=passed,
            details={
                "passing_datasets": passing_datasets,
                "evaluable_datasets": evaluable_datasets,
                "applicable_datasets": total_applicable,
                "pass_rate": pass_rate,
                "dataset_details": dataset_details,
            },
            evidence_summary=f"Effect sign preserved between Low and High volatility regimes on {passing_datasets}/{total_applicable} ({pass_rate:.1%}) applicable datasets (threshold >= 75%).",
        )

    @classmethod
    def _compute_hypothesis_effect(
        cls,
        hypothesis_name: str,
        blocks: Sequence[TradingDayBlock],
    ) -> float | None:
        """Compute the direction/magnitude of a primary hypothesis effect on a subset of blocks."""
        if not blocks:
            return None

        if hypothesis_name == "H1":
            # Normalized range difference: London - Asia
            diffs: list[float] = []
            for b in blocks:
                if b.asian and b.london and b.asian.open_price > 0 and b.london.open_price > 0:
                    a_range = float(b.asian.high_price - b.asian.low_price) / float(b.asian.open_price)
                    l_range = float(b.london.high_price - b.london.low_price) / float(b.london.open_price)
                    diffs.append(l_range - a_range)
            return float(np.median(diffs)) if diffs else None

        elif hypothesis_name == "H2":
            # SDER difference: London - Asia
            diffs = []
            for b in blocks:
                if b.asian and b.london:
                    a_width = float(b.asian.high_price - b.asian.low_price)
                    l_width = float(b.london.high_price - b.london.low_price)
                    if a_width > 0 and l_width > 0:
                        a_sder = abs(float(b.asian.close_price - b.asian.open_price)) / a_width
                        l_sder = abs(float(b.london.close_price - b.london.open_price)) / l_width
                        diffs.append(l_sder - a_sder)
            return float(np.median(diffs)) if diffs else None

        elif hypothesis_name == "H3":
            # Reversal frequency comparison: London vs Asian
            from athena.research.r001.hypotheses import compute_session_reversal

            diffs = []
            for b in blocks:
                if b.asian and b.london:
                    a_rev = 1.0 if compute_session_reversal(b.asian) else 0.0
                    l_rev = 1.0 if compute_session_reversal(b.london) else 0.0
                    diffs.append(l_rev - a_rev)
            return float(np.mean(diffs)) if diffs else None

        elif hypothesis_name == "H4":
            # Breakout rate: London vs NY
            l_breaks = 0
            ny_breaks = 0
            count = 0
            for b in blocks:
                if b.asian and b.london and b.new_york:
                    a_h = float(b.asian.high_price)
                    a_l = float(b.asian.low_price)
                    if a_h > a_l:
                        count += 1
                        if float(b.london.high_price) > a_h or float(b.london.low_price) < a_l:
                            l_breaks += 1
                        if float(b.new_york.high_price) > a_h or float(b.new_york.low_price) < a_l:
                            ny_breaks += 1
            return float((l_breaks - ny_breaks) / count) if count > 0 else None

        elif hypothesis_name == "H5":
            # PBER delta: London - NY
            deltas: list[float] = []
            for b in blocks:
                if b.asian and b.london and b.new_york:
                    a_h = float(b.asian.high_price)
                    a_l = float(b.asian.low_price)
                    w = a_h - a_l
                    if w > 0:
                        l_pber = max(0.0, float(b.london.high_price) - a_h) / w
                        ny_pber = max(0.0, float(b.new_york.high_price) - a_h) / w
                        if l_pber > 0 or ny_pber > 0:
                            deltas.append(l_pber - ny_pber)
            return float(np.median(deltas)) if deltas else None

        return None

    @classmethod
    def evaluate_hypothesis_robustness(
        cls,
        hypothesis_name: str,
        study_result: R001StudyResult,
        blocks_map: dict[str, list[TradingDayBlock]],
    ) -> HypothesisRobustnessResult:
        """Evaluate all 4 discrete robustness gates and assign Section 10 verdict category."""
        gate_1 = cls.evaluate_gate_1_symbol(hypothesis_name, study_result)
        gate_2 = cls.evaluate_gate_2_timeframe(hypothesis_name, study_result)
        gate_3 = cls.evaluate_gate_3_temporal(hypothesis_name, blocks_map)
        gate_4 = cls.evaluate_gate_4_volatility(hypothesis_name, blocks_map)

        passed_count = sum([gate_1.passed, gate_2.passed, gate_3.passed, gate_4.passed])

        # Obtain global Family A significance and effect size from study_result
        h_globals = [
            h for h in study_result.global_family_a.hypotheses
            if h.hypothesis_name.upper() == hypothesis_name.upper() and h.status == StatisticalResultStatus.VALID
        ]
        sig_count = sum(1 for h in h_globals if h.is_significant_global)
        total_valid = len(h_globals)
        globally_significant = (sig_count / total_valid >= 0.5) if total_valid > 0 else False

        # Section 10 Decision Framework classification
        # Check sub-period flip
        temporal_details = gate_3.details.get("dataset_details", {})
        subperiod_flipped = any(not d.get("same_sign", True) for d in temporal_details.values())

        if globally_significant:
            if subperiod_flipped and not gate_3.passed:
                verdict = "NON-ROBUST"
                rationale = "Statistically significant in Family A, but effect flips sign across temporal sub-periods."
            elif passed_count >= 3:
                verdict = "STRONG EVIDENCE"
                rationale = f"p < 0.01 (Holm FWER), passes {passed_count}/4 Robustness Gates (threshold >= 3)."
            elif passed_count == 2:
                verdict = "MODERATE EVIDENCE"
                rationale = f"p < 0.01 (Holm FWER), passes {passed_count}/4 Robustness Gates (threshold == 2)."
            else:
                verdict = "WEAK / EXPLORATORY"
                rationale = f"p < 0.01 (Holm FWER), but passes only {passed_count}/4 Robustness Gates (< 2)."
        else:
            # Failure to reject or weak
            if passed_count >= 2:
                verdict = "WEAK / EXPLORATORY"
                rationale = f"Not globally significant at alpha=0.01 under Family A FWER, passes {passed_count}/4 gates."
            else:
                verdict = "NO EVIDENCE"
                rationale = f"Failure to reject null hypothesis under Family A FWER and passes only {passed_count}/4 gates."

        return HypothesisRobustnessResult(
            hypothesis_name=hypothesis_name,
            gate_1_symbol=gate_1,
            gate_2_timeframe=gate_2,
            gate_3_temporal=gate_3,
            gate_4_volatility=gate_4,
            passed_gate_count=passed_count,
            decision_verdict=verdict,
            verdict_rationale=rationale,
        )

    @classmethod
    def evaluate_study_robustness(
        cls,
        study_result: R001StudyResult,
        blocks_map: dict[str, list[TradingDayBlock]],
    ) -> RobustnessMatrix:
        """Evaluate discrete 4-gate robustness across all primary hypotheses H1..H5."""
        hyp_results: dict[str, HypothesisRobustnessResult] = {}
        for h_name in cls.HYPOTHESIS_NAMES:
            hyp_results[h_name] = cls.evaluate_hypothesis_robustness(h_name, study_result, blocks_map)

        return RobustnessMatrix(
            status=StatisticalResultStatus.VALID,
            hypothesis_evaluations=hyp_results,
            symbol_robustness={"evaluated": True},
            timeframe_robustness={"evaluated": True},
            subperiod_robustness={"evaluated": True},
            volatility_robustness={"evaluated": True},
            verdict="EVALUATED",
        )
