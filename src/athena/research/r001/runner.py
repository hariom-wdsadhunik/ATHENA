"""Program Orchestration Engine for ATHENA R001 — Market Session Structure Research Program.

Provides R001DatasetRunner for single-dataset H1..H5 execution with bootstrap confidence
interval estimation, local Family A Holm-Bonferroni FWER adjustment, and R001StudyAggregator
for global 70-unit Family A confirmatory FWER step-down adjustment across 14 datasets.
"""

import math
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

import numpy as np

from athena.research.r001.bootstrap import TradingDayBlockBootstrap
from athena.research.r001.hypotheses import (
    H1Engine,
    H2Engine,
    H3Engine,
    H4Engine,
    H5Engine,
    compute_session_breakout,
    compute_session_pber,
    compute_session_reversal,
    compute_session_sder,
    compute_session_volatility,
)
from athena.research.r001.models import (
    BCaResult,
    DatasetReference,
    PBERObservation,
    PrimaryHypothesisSummary,
    R001DatasetResult,
    R001GlobalFamilyAResult,
    R001LocalFamilyAResult,
    R001StudyResult,
    StatisticalResultStatus,
    TradingDayBlock,
    get_git_revision_hash,
)
from athena.research.r001.stats import (
    cochran_q_test,
    friedman_test,
    holm_bonferroni_adjust,
    mcnemar_test,
)


class R001DatasetRunner:
    """Executes H1..H5 hypothesis engines on a single dataset, calculates BCa bootstrap CIs,

    and performs local per-dataset 5-hypothesis Family A Holm-Bonferroni FWER adjustment.
    """

    def __init__(
        self,
        dataset_ref: DatasetReference,
        blocks: list[TradingDayBlock],
        session_bars_map: dict[date, dict[str, list[dict[str, Any]]]] | None = None,
        bootstrap_iterations: int = 2000,
        random_seed: int = 42,
        alpha: float = 0.01,
    ) -> None:
        self.dataset_ref = dataset_ref
        self.blocks = blocks
        self.session_bars_map = session_bars_map or {}
        self.bootstrap_iterations = bootstrap_iterations
        self.random_seed = random_seed
        self.alpha = alpha

    def _compute_bca(self, hypothesis_name: str) -> BCaResult | None:
        """Compute BCa bootstrap CI for a given hypothesis on dataset blocks."""
        matched_blocks = [b for b in self.blocks if b.has_all_sessions]
        n = len(matched_blocks)
        if n < 3:
            return BCaResult(status="DEGENERATE", message=f"Sample size n={n} insufficient for BCa (minimum n=3).")

        try:
            if hypothesis_name == "H1":
                matrix = np.zeros((n, 3), dtype=np.float64)
                for i, b in enumerate(matched_blocks):
                    assert b.asian and b.london and b.new_york
                    matrix[i, 0] = compute_session_volatility(b.asian)
                    matrix[i, 1] = compute_session_volatility(b.london)
                    matrix[i, 2] = compute_session_volatility(b.new_york)
                return TradingDayBlockBootstrap.compute_bca_ci(
                    data=matrix,
                    statistic_fn=lambda m: float(friedman_test(m).statistic),
                    iterations=self.bootstrap_iterations,
                    random_seed=self.random_seed,
                )

            elif hypothesis_name == "H2":
                matrix = np.zeros((n, 3), dtype=np.float64)
                for i, b in enumerate(matched_blocks):
                    assert b.asian and b.london and b.new_york
                    matrix[i, 0] = compute_session_sder(b.asian)
                    matrix[i, 1] = compute_session_sder(b.london)
                    matrix[i, 2] = compute_session_sder(b.new_york)
                return TradingDayBlockBootstrap.compute_bca_ci(
                    data=matrix,
                    statistic_fn=lambda m: float(friedman_test(m).statistic),
                    iterations=self.bootstrap_iterations,
                    random_seed=self.random_seed,
                )

            elif hypothesis_name == "H3":
                matrix = np.zeros((n, 3), dtype=np.float64)
                for i, b in enumerate(matched_blocks):
                    assert b.asian and b.london and b.new_york
                    matrix[i, 0] = 1.0 if compute_session_reversal(b.asian) else 0.0
                    matrix[i, 1] = 1.0 if compute_session_reversal(b.london) else 0.0
                    matrix[i, 2] = 1.0 if compute_session_reversal(b.new_york) else 0.0
                return TradingDayBlockBootstrap.compute_bca_ci(
                    data=matrix,
                    statistic_fn=lambda m: float(cochran_q_test(m).statistic),
                    iterations=self.bootstrap_iterations,
                    random_seed=self.random_seed,
                )

            elif hypothesis_name == "H4":
                matrix = np.zeros((n, 3), dtype=np.float64)
                for i, b in enumerate(matched_blocks):
                    assert b.asian and b.london and b.new_york
                    a_high, a_low = b.asian.high_price, b.asian.low_price
                    matrix[i, 0] = 0.0
                    matrix[i, 1] = 1.0 if compute_session_breakout(b.london, a_high, a_low) else 0.0
                    matrix[i, 2] = 1.0 if compute_session_breakout(b.new_york, a_high, a_low) else 0.0
                return TradingDayBlockBootstrap.compute_bca_ci(
                    data=matrix,
                    statistic_fn=lambda m: float(mcnemar_test(m[:, 1], m[:, 2]).statistic),
                    iterations=self.bootstrap_iterations,
                    random_seed=self.random_seed,
                )

            elif hypothesis_name == "H5":
                lon_list: list[float] = []
                ny_list: list[float] = []
                for b in matched_blocks:
                    if b.asian and b.asian.is_present and b.london and b.new_york:
                        a_high, a_low = b.asian.high_price, b.asian.low_price
                        date_bars = self.session_bars_map.get(b.trading_date, {}) if self.session_bars_map else {}
                        l_bars = date_bars.get("London") or date_bars.get("london")
                        ny_bars = date_bars.get("New York") or date_bars.get("new_york") or date_bars.get("ny")

                        l_obs = compute_session_pber(b.london, a_high, a_low, session_bars=l_bars)
                        ny_obs = compute_session_pber(b.new_york, a_high, a_low, session_bars=ny_bars)

                        if l_obs.breakout_occurred and l_obs.pber is not None and ny_obs.breakout_occurred and ny_obs.pber is not None:
                            lon_list.append(l_obs.pber)
                            ny_list.append(ny_obs.pber)

                if len(lon_list) < 3:
                    return BCaResult(status="DEGENERATE", message=f"Matched PBER paired sample size n={len(lon_list)} insufficient for BCa (minimum n=3).")

                paired_mat = np.column_stack([np.array(lon_list), np.array(ny_list)])
                return TradingDayBlockBootstrap.compute_bca_ci(
                    data=paired_mat,
                    statistic_fn=lambda m: float(np.mean(m[:, 0] - m[:, 1])),
                    iterations=self.bootstrap_iterations,
                    random_seed=self.random_seed,
                )

            return None
        except Exception as err:
            return BCaResult(status="UNAVAILABLE", message=str(err))

    def execute(self) -> R001DatasetResult:
        """Run H1..H5 hypothesis engines and build R001DatasetResult."""
        dataset_id = self.dataset_ref.dataset_id

        # 1. H1 Execution
        h1_res = H1Engine.evaluate_blocks(
            self.blocks,
            dataset_id=dataset_id,
            symbol=self.dataset_ref.symbol,
            timeframe=self.dataset_ref.timeframe,
            alpha=self.alpha,
        )
        # 2. H2 Execution
        h2_res = H2Engine.evaluate_blocks(
            self.blocks,
            dataset_id=dataset_id,
            symbol=self.dataset_ref.symbol,
            timeframe=self.dataset_ref.timeframe,
            alpha=self.alpha,
        )
        # 3. H3 Execution
        h3_res = H3Engine.evaluate_blocks(
            self.blocks,
            dataset_id=dataset_id,
            symbol=self.dataset_ref.symbol,
            timeframe=self.dataset_ref.timeframe,
            alpha=self.alpha,
        )
        # 4. H4 Execution
        h4_res = H4Engine.evaluate_blocks(
            self.blocks,
            dataset_id=dataset_id,
            symbol=self.dataset_ref.symbol,
            timeframe=self.dataset_ref.timeframe,
            alpha=self.alpha,
        )
        # 5. H5 Execution
        london_pber_obs: list[PBERObservation] = []
        ny_pber_obs: list[PBERObservation] = []
        for block in self.blocks:
            if block.asian is not None and block.asian.is_present:
                a_high = block.asian.high_price
                a_low = block.asian.low_price
                date_bars = self.session_bars_map.get(block.trading_date, {}) if self.session_bars_map else {}
                l_bars = date_bars.get("London") or date_bars.get("london")
                ny_bars = date_bars.get("New York") or date_bars.get("new_york") or date_bars.get("ny")

                ny_first_breakout_ts = None
                if block.new_york is not None and block.new_york.is_present and ny_bars:
                    for b in ny_bars:
                        c_p = float(b["close"])
                        if c_p > a_high or c_p < a_low:
                            ny_first_breakout_ts = b["timestamp"]
                            break

                if block.london is not None and block.london.is_present:
                    l_obs = compute_session_pber(
                        block.london,
                        asian_high=a_high,
                        asian_low=a_low,
                        session_bars=l_bars,
                        next_session_first_breakout_ts=ny_first_breakout_ts,
                    )
                    london_pber_obs.append(l_obs)

                if block.new_york is not None and block.new_york.is_present:
                    ny_obs = compute_session_pber(
                        block.new_york,
                        asian_high=a_high,
                        asian_low=a_low,
                        session_bars=ny_bars,
                    )
                    ny_pber_obs.append(ny_obs)

        h5_res = H5Engine.evaluate_observations(
            london_obs=london_pber_obs,
            ny_obs=ny_pber_obs,
            dataset_id=dataset_id,
            symbol=self.dataset_ref.symbol,
            timeframe=self.dataset_ref.timeframe,
            alpha=self.alpha,
        )

        h1_bca = self._compute_bca("H1")
        h2_bca = self._compute_bca("H2")
        h3_bca = self._compute_bca("H3")
        h4_bca = self._compute_bca("H4")
        h5_bca = self._compute_bca("H5")

        raw_summaries = [
            PrimaryHypothesisSummary(
                hypothesis_name="H1",
                dataset_id=dataset_id,
                sample_size_n=h1_res.matched_days_count,
                statistic_value=float(h1_res.omnibus_statistic),
                p_value_raw=float(h1_res.omnibus_p_value),
                bca_ci=h1_bca,
                status=h1_res.status,
                metadata={"kendalls_w": h1_res.kendalls_w},
            ),
            PrimaryHypothesisSummary(
                hypothesis_name="H2",
                dataset_id=dataset_id,
                sample_size_n=h2_res.matched_days_count,
                statistic_value=float(h2_res.omnibus_statistic),
                p_value_raw=float(h2_res.omnibus_p_value),
                bca_ci=h2_bca,
                status=h2_res.status,
                metadata={"kendalls_w": h2_res.kendalls_w},
            ),
            PrimaryHypothesisSummary(
                hypothesis_name="H3",
                dataset_id=dataset_id,
                sample_size_n=h3_res.matched_days_count,
                statistic_value=float(h3_res.omnibus_statistic),
                p_value_raw=float(h3_res.omnibus_p_value),
                bca_ci=h3_bca,
                status=h3_res.status,
                metadata={"degrees_of_freedom": h3_res.degrees_of_freedom},
            ),
            PrimaryHypothesisSummary(
                hypothesis_name="H4",
                dataset_id=dataset_id,
                sample_size_n=h4_res.matched_days_count,
                statistic_value=float(h4_res.omnibus_statistic),
                p_value_raw=float(h4_res.omnibus_p_value),
                bca_ci=h4_bca,
                status=h4_res.status,
                metadata={"degrees_of_freedom": h4_res.degrees_of_freedom},
            ),
            PrimaryHypothesisSummary(
                hypothesis_name="H5",
                dataset_id=dataset_id,
                sample_size_n=h5_res.matched_days_count,
                statistic_value=float(h5_res.omnibus_statistic),
                p_value_raw=float(h5_res.omnibus_p_value),
                bca_ci=h5_bca,
                status=h5_res.status,
                metadata={"rank_biserial_r": h5_res.rank_biserial_correlation},
            ),
        ]

        # Local Holm-Bonferroni adjustment across 5 hypotheses with fixed M=5
        for s in raw_summaries:
            if not math.isfinite(s.p_value_raw) or s.p_value_raw < 0.0 or s.p_value_raw > 1.0:
                raise ValueError(f"Hypothesis {s.hypothesis_name} has invalid raw p-value: {s.p_value_raw}")

        local_placeholders = [
            s.p_value_raw if s.status == StatisticalResultStatus.VALID else 1.0 for s in raw_summaries
        ]
        local_adj_ps = holm_bonferroni_adjust(local_placeholders)

        local_summaries: list[PrimaryHypothesisSummary] = []
        sig_count = 0
        for s, adj_p in zip(raw_summaries, local_adj_ps, strict=True):
            if s.status == StatisticalResultStatus.VALID:
                is_sig = bool(adj_p < self.alpha)
            else:
                is_sig = False  # Unavailable units cannot reject

            if is_sig:
                sig_count += 1

            local_summaries.append(
                PrimaryHypothesisSummary(
                    hypothesis_name=s.hypothesis_name,
                    dataset_id=s.dataset_id,
                    sample_size_n=s.sample_size_n,
                    statistic_value=s.statistic_value,
                    p_value_raw=s.p_value_raw,
                    p_value_adjusted_local=adj_p,
                    is_significant_local=is_sig,
                    bca_ci=s.bca_ci,
                    status=s.status,
                    metadata=s.metadata,
                )
            )

        local_family = R001LocalFamilyAResult(
            dataset_id=dataset_id,
            alpha=self.alpha,
            hypotheses=local_summaries,
            significant_count=sig_count,
        )

        h_map = {s.hypothesis_name: s for s in local_summaries}
        sample_size_days = len(self.blocks)

        return R001DatasetResult(
            dataset_ref=self.dataset_ref,
            sample_size_trading_days=sample_size_days,
            h1=h_map["H1"],
            h2=h_map["H2"],
            h3=h_map["H3"],
            h4=h_map["H4"],
            h5=h_map["H5"],
            local_family_a=local_family,
        )


def adjust_family_a_holm(
    summaries: Sequence[PrimaryHypothesisSummary],
    alpha: float = 0.01,
    expected_m: int | None = 70,
) -> list[PrimaryHypothesisSummary]:
    """Apply fixed-M Holm-Bonferroni FWER step-down adjustment across PrimaryHypothesisSummary vector.

    Enforces:
      1. Fixed family size M (default 70 for global Family A, or configured expected_m).
      2. Non-valid units (INSUFFICIENT_DATA, DEGENERATE, INVALID_INPUT, etc.) use p=1.0 placeholder
         for ranking and multiplier denominator, while strictly preserving original unit status.
      3. Unavailable/non-valid units cannot reject (is_significant_global = False).
      4. Strict input validation: non-finite or out-of-bounds ([0.0, 1.0]) raw p-values raise ValueError.
      5. Cumulative Holm monotonicity and exact remapping back to original input indices.
    """
    m = len(summaries)
    if expected_m is not None and m != expected_m:
        raise ValueError(f"Family A adjustment requires exactly M={expected_m} units, got {m}.")

    if m == 0:
        return []

    placeholders: list[float] = []
    for s in summaries:
        raw_p = s.p_value_raw
        if not math.isfinite(raw_p) or raw_p < 0.0 or raw_p > 1.0:
            raise ValueError(f"Unit {s.dataset_id} {s.hypothesis_name} has invalid/non-finite raw p-value: {raw_p}")
        if s.status == StatisticalResultStatus.VALID:
            placeholders.append(raw_p)
        else:
            placeholders.append(1.0)

    adj_ps = holm_bonferroni_adjust(placeholders)

    updated: list[PrimaryHypothesisSummary] = []
    for s, adj_p in zip(summaries, adj_ps, strict=True):
        is_sig = bool(adj_p < alpha) if s.status == StatisticalResultStatus.VALID else False

        updated.append(
            PrimaryHypothesisSummary(
                hypothesis_name=s.hypothesis_name,
                dataset_id=s.dataset_id,
                sample_size_n=s.sample_size_n,
                statistic_value=s.statistic_value,
                p_value_raw=s.p_value_raw,
                p_value_adjusted_local=s.p_value_adjusted_local,
                p_value_adjusted_global=adj_p,
                is_significant_local=s.is_significant_local,
                is_significant_global=is_sig,
                bca_ci=s.bca_ci,
                status=s.status,
                metadata=s.metadata,
            )
        )
    return updated


class R001StudyAggregator:
    """Aggregates per-dataset results into authoritative global 70-unit Family A Holm-Bonferroni FWER step-down adjustment."""

    def __init__(self, alpha: float = 0.01, fixed_family_m: int | None = None) -> None:
        self.alpha = alpha
        self.fixed_family_m = fixed_family_m

    def aggregate(
        self,
        dataset_results: list[R001DatasetResult],
        mc_validations: list[Any] | None = None,
        execution_timestamp_utc: str | None = None,
    ) -> R001StudyResult:
        """Collect all primary hypothesis tests across datasets, perform global Holm-Bonferroni step-down,

        and construct complete R001StudyResult.
        """
        sorted_datasets = sorted(dataset_results, key=lambda ds: ds.dataset_ref.dataset_id)
        all_summaries: list[PrimaryHypothesisSummary] = []
        for ds in sorted_datasets:
            all_summaries.extend([ds.h1, ds.h2, ds.h3, ds.h4, ds.h5])

        expected_m = self.fixed_family_m if self.fixed_family_m is not None else len(all_summaries)
        updated_summaries = adjust_family_a_holm(all_summaries, alpha=self.alpha, expected_m=expected_m)
        global_sig_count = sum(1 for s in updated_summaries if s.is_significant_global)

        lookup: dict[tuple[str, str], PrimaryHypothesisSummary] = {
            (s.dataset_id, s.hypothesis_name): s for s in updated_summaries
        }

        updated_dataset_results: list[R001DatasetResult] = []
        for ds in dataset_results:
            d_id = ds.dataset_ref.dataset_id
            u_h1 = lookup[(d_id, "H1")]
            u_h2 = lookup[(d_id, "H2")]
            u_h3 = lookup[(d_id, "H3")]
            u_h4 = lookup[(d_id, "H4")]
            u_h5 = lookup[(d_id, "H5")]

            u_local_hypotheses = [
                lookup[(d_id, h.hypothesis_name)] for h in ds.local_family_a.hypotheses
            ]
            u_local_family = R001LocalFamilyAResult(
                dataset_id=d_id,
                alpha=ds.local_family_a.alpha,
                hypotheses=u_local_hypotheses,
                significant_count=ds.local_family_a.significant_count,
            )

            updated_dataset_results.append(
                R001DatasetResult(
                    dataset_ref=ds.dataset_ref,
                    sample_size_trading_days=ds.sample_size_trading_days,
                    h1=u_h1,
                    h2=u_h2,
                    h3=u_h3,
                    h4=u_h4,
                    h5=u_h5,
                    local_family_a=u_local_family,
                )
            )

        global_family = R001GlobalFamilyAResult(
            alpha=self.alpha,
            total_tests=len(updated_summaries),
            significant_count=global_sig_count,
            hypotheses=updated_summaries,
        )

        ts = execution_timestamp_utc or datetime.now().isoformat()

        return R001StudyResult(
            study_id="R001_MARKET_SESSION_STRUCTURE",
            git_revision=get_git_revision_hash(),
            execution_timestamp_utc=ts,
            total_datasets=len(updated_dataset_results),
            dataset_results=updated_dataset_results,
            global_family_a=global_family,
            mc_validations=mc_validations or [],
        )
