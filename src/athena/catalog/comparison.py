"""Experiment Comparison Engine for ATHENA v2.

Compares any N quantitative experiments side-by-side across performance,
validation, risk, and statistical significance metrics.
"""

from collections.abc import Sequence

from athena.catalog.models import ComparisonMatrix, ExperimentRecord, MetricComparison
from athena.catalog.registry import CatalogError


class ExperimentComparisonEngine:
    """Side-by-side comparison engine for quantitative experiment records."""

    STANDARD_METRICS = [
        "sharpe_ratio",
        "sortino_ratio",
        "calmar_ratio",
        "cagr",
        "total_return",
        "max_drawdown",
        "win_rate",
        "profit_factor",
        "expectancy",
        "probabilistic_sharpe_ratio",
        "deflated_sharpe_ratio",
        "p_value",
        "var_95",
        "cvar_95",
    ]

    def compare(
        self,
        experiments: Sequence[ExperimentRecord],
        metric_names: Sequence[str] | None = None,
    ) -> ComparisonMatrix:
        """Compare N experiment records side-by-side.

        Args:
            experiments: Sequence of ExperimentRecord objects to compare.
            metric_names: Optional custom sequence of metric names to compare.

        Returns:
            ComparisonMatrix root container.
        """
        if not experiments:
            raise CatalogError("Comparison requires at least 1 experiment record.")

        exp_ids = [exp.experiment_id for exp in experiments]
        target_metrics = metric_names or self.STANDARD_METRICS

        metric_comparisons: list[MetricComparison] = []
        notes: list[str] = []

        for m_name in target_metrics:
            values: dict[str, float] = {}
            for exp in experiments:
                val = float(exp.metrics.get(m_name, 0.0))
                values[exp.experiment_id] = val

            # Higher is better for most metrics, EXCEPT max_drawdown, p_value, var_95, cvar_95
            is_lower_better = m_name in ["max_drawdown", "p_value", "var_95", "cvar_95"]

            if is_lower_better:
                # For drawdowns (-0.10 is better than -0.30)
                best_id = min(values.keys(), key=lambda k: values[k]) if m_name in ["p_value"] else max(values.keys(), key=lambda k: values[k])
                worst_id = max(values.keys(), key=lambda k: values[k]) if m_name in ["p_value"] else min(values.keys(), key=lambda k: values[k])
            else:
                best_id = max(values.keys(), key=lambda k: values[k])
                worst_id = min(values.keys(), key=lambda k: values[k])

            metric_comparisons.append(
                MetricComparison(
                    metric_name=m_name,
                    values=values,
                    best_experiment_id=best_id,
                    worst_experiment_id=worst_id,
                )
            )

        # Generate summary notes
        significant_count = sum(1 for exp in experiments if exp.metrics.get("is_statistically_significant", False))
        notes.append(f"Compared {len(experiments)} experiments across {len(metric_comparisons)} metrics.")
        notes.append(f"{significant_count}/{len(experiments)} experiments passed statistical significance gates.")

        return ComparisonMatrix(
            experiment_ids=exp_ids,
            metrics_comparison=metric_comparisons,
            summary_notes=notes,
        )
