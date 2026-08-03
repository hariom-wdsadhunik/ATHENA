"""Experiment Ranking Engine for ATHENA v2.

Implements configurable multi-metric composite scoring and Pareto efficiency ranking
to rank and evaluate quantitative research experiments.
"""

from collections.abc import Sequence

import numpy as np

from athena.catalog.models import ExperimentRecord, RankedExperiment, RankingResult
from athena.catalog.registry import CatalogError


class ExperimentRankingEngine:
    """Multi-metric composite scoring and Pareto frontier ranking engine."""

    DEFAULT_WEIGHTS = {
        "sharpe_ratio": 0.40,
        "probabilistic_sharpe_ratio": 0.30,
        "cagr": 0.20,
        "max_drawdown": 0.10,  # Less negative is better
    }

    def rank(
        self,
        experiments: Sequence[ExperimentRecord],
        weights: dict[str, float] | None = None,
    ) -> RankingResult:
        """Rank experiments using composite metric scoring and compute Pareto efficiency.

        Args:
            experiments: Sequence of ExperimentRecord objects.
            weights: Optional dictionary mapping metric names to relative importance weights.

        Returns:
            RankingResult container with ranked experiments and Pareto frontier IDs.
        """
        if not experiments:
            raise CatalogError("Ranking requires at least 1 experiment record.")

        scoring_weights = weights or self.DEFAULT_WEIGHTS
        weight_sum = sum(abs(w) for w in scoring_weights.values())
        norm_weights = {k: v / max(weight_sum, 1e-8) for k, v in scoring_weights.items()}

        # 1. Normalize metric values across experiments [0.0, 1.0]
        metric_arrays: dict[str, np.ndarray] = {}
        for m_name in norm_weights:
            raw_vals = np.array([exp.metrics.get(m_name, 0.0) for exp in experiments], dtype=float)
            min_v, max_v = np.min(raw_vals), np.max(raw_vals)
            rng = max_v - min_v
            norm_vals = (raw_vals - min_v) / rng if rng > 1e-8 else np.ones_like(raw_vals) * 0.5
            metric_arrays[m_name] = norm_vals

        # 2. Compute Composite Score
        composite_scores = np.zeros(len(experiments), dtype=float)
        for m_name, w in norm_weights.items():
            composite_scores += w * metric_arrays[m_name]

        # 3. Compute Pareto Frontier (Non-dominated set)
        # We consider Sharpe ratio (maximize) and Max Drawdown (maximize / less negative)
        pareto_flags = self._compute_pareto_efficiency(experiments)

        # 4. Assemble Ranked Experiment Objects
        ranked_list: list[RankedExperiment] = []
        sorted_indices = np.argsort(-composite_scores)

        pareto_ids: list[str] = []
        for rank_idx, idx in enumerate(sorted_indices, start=1):
            idx_int = int(idx)
            exp = experiments[idx_int]
            is_pareto = bool(pareto_flags[idx_int])
            if is_pareto:
                pareto_ids.append(exp.experiment_id)

            ranked_list.append(
                RankedExperiment(
                    rank=rank_idx,
                    experiment_id=exp.experiment_id,
                    composite_score=float(composite_scores[idx_int]),
                    is_pareto_efficient=is_pareto,
                    metrics=exp.metrics,
                )
            )

        return RankingResult(
            scoring_weights=norm_weights,
            ranked_experiments=ranked_list,
            pareto_efficient_ids=pareto_ids,
        )

    def _compute_pareto_efficiency(self, experiments: Sequence[ExperimentRecord]) -> list[bool]:
        """Compute Pareto efficiency boolean flags across experiments.

        An experiment is Pareto efficient if no other experiment strictly dominates it
        across both Sharpe Ratio and Max Drawdown.
        """
        n = len(experiments)
        if n == 0:
            return []

        sharpes = np.array([exp.metrics.get("sharpe_ratio", 0.0) for exp in experiments], dtype=float)
        drawdowns = np.array([exp.metrics.get("max_drawdown", 0.0) for exp in experiments], dtype=float)

        is_efficient = [True] * n
        for i in range(n):
            for j in range(n):
                if i != j and (sharpes[j] >= sharpes[i] and drawdowns[j] >= drawdowns[i]) and (
                    sharpes[j] > sharpes[i] or drawdowns[j] > drawdowns[i]
                ):
                    is_efficient[i] = False
                    break

        return is_efficient
