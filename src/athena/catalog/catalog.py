"""Experiment Catalog for ATHENA v2.

Provides searching, sorting, multi-criteria filtering, and tagging capabilities
over hundreds or thousands of registered quantitative research experiments.
"""

from re import Pattern
from typing import Any

from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry


class ExperimentCatalog:
    """Searchable, sortable, and filterable catalog facade."""

    def __init__(self, registry: ExperimentRegistry | None = None) -> None:
        self.registry = registry or ExperimentRegistry()

    def get(self, experiment_id: str) -> ExperimentRecord | None:
        """Retrieve experiment record by ID."""
        return self.registry.get(experiment_id)

    def search(self, query: str | Pattern[str]) -> list[ExperimentRecord]:
        """Search experiment records by string or regular expression pattern.

        Matches across experiment_id, strategy_name, symbol, and tags.
        """
        records = self.registry.list_records()
        if not query:
            return records

        results: list[ExperimentRecord] = []

        for rec in records:
            searchable_text = (
                f"{rec.experiment_id} {rec.strategy_name} {rec.symbol} {' '.join(rec.tags)}".lower()
            )
            if isinstance(query, Pattern):
                if query.search(searchable_text):
                    results.append(rec)
            else:
                q_str = str(query).lower()
                if q_str in searchable_text:
                    results.append(rec)

        return results

    def filter(
        self,
        symbol: str | None = None,
        strategy_name: str | None = None,
        validation_method: str | None = None,
        min_sharpe: float | None = None,
        max_sharpe: float | None = None,
        min_win_rate: float | None = None,
        max_drawdown_depth: float | None = None,  # e.g. -0.20 (must be >= -0.20)
        is_statistically_significant: bool | None = None,
        tags: list[str] | None = None,
    ) -> list[ExperimentRecord]:
        """Filter experiment records by domain properties and metric thresholds."""
        records = self.registry.list_records()
        filtered: list[ExperimentRecord] = []

        for rec in records:
            metrics = rec.metrics

            if symbol and rec.symbol.lower() != symbol.lower():
                continue
            if strategy_name and rec.strategy_name.lower() != strategy_name.lower():
                continue
            if validation_method and rec.validation_method.lower() != validation_method.lower():
                continue

            sharpe = metrics.get("sharpe_ratio", 0.0)
            if min_sharpe is not None and sharpe < min_sharpe:
                continue
            if max_sharpe is not None and sharpe > max_sharpe:
                continue

            win_rate = metrics.get("win_rate", 0.0)
            if min_win_rate is not None and win_rate < min_win_rate:
                continue

            mdd = metrics.get("max_drawdown", 0.0)
            if max_drawdown_depth is not None and mdd < max_drawdown_depth:
                continue

            if is_statistically_significant is not None:
                sig_flag = bool(metrics.get("is_statistically_significant", False))
                if sig_flag != is_statistically_significant:
                    continue

            if tags:
                rec_tags_lower = [t.lower() for t in rec.tags]
                if not any(t.lower() in rec_tags_lower for t in tags):
                    continue

            filtered.append(rec)

        return filtered

    def sort(
        self,
        records: list[ExperimentRecord] | None = None,
        by: str = "sharpe_ratio",
        ascending: bool = False,
    ) -> list[ExperimentRecord]:
        """Sort experiment records by a metric name or metadata property."""
        target_records = records if records is not None else self.registry.list_records()

        def key_fn(rec: ExperimentRecord) -> Any:
            if hasattr(rec, by):
                return getattr(rec, by)
            return rec.metrics.get(by, 0.0)

        return sorted(target_records, key=key_fn, reverse=not ascending)
