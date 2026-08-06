"""Evidence retriever for AI Research Scientist (ENG-19).

Provides zero-copy direct lookup into ExperimentCatalog and ExperimentRegistry,
constructing immutable Citation objects with SHA-256 provenance hashes.
"""

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.scientist.models import Citation


class EvidenceRetriever:
    """Retrieves empirical evidence records and constructs traceable Citations."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog

    def get_citation_for_experiment(self, exp_id: str) -> Citation | None:
        """Fetch an experiment by ID and convert to Citation."""
        record = self.catalog.registry.get(exp_id)
        if record is None:
            return None
        return self._record_to_citation(record)

    def search_evidence(
        self,
        strategy_name: str | None = None,
        symbol: str | None = None,
        timeframe: str | None = None,
        min_dsr: float | None = None,
        max_p_value: float | None = None,
        limit: int = 10,
    ) -> list[Citation]:
        """Search empirical records and return matching Citations."""
        records = self.catalog.registry.list_records()
        filtered: list[ExperimentRecord] = []

        for r in records:
            if strategy_name and r.strategy_name != strategy_name:
                continue
            if symbol and r.symbol != symbol:
                continue
            if timeframe and r.timeframe != timeframe:
                continue
            dsr = r.metrics.get("deflated_sharpe_ratio", 0.0)
            if min_dsr is not None and dsr < min_dsr:
                continue
            pval = r.metrics.get("p_value", 1.0)
            if max_p_value is not None and pval > max_p_value:
                continue
            filtered.append(r)

        # Sort by DSR descending
        filtered.sort(
            key=lambda x: x.metrics.get("deflated_sharpe_ratio", 0.0),
            reverse=True,
        )
        return [self._record_to_citation(r) for r in filtered[:limit]]

    def _record_to_citation(self, record: ExperimentRecord) -> Citation:
        desc = (
            f"Experiment {record.experiment_id} ({record.strategy_name} on "
            f"{record.symbol}/{record.timeframe}): Sharpe={record.metrics.get('sharpe_ratio', 0.0):.2f}, "
            f"DSR={record.metrics.get('deflated_sharpe_ratio', 0.0):.2f}, "
            f"p={record.metrics.get('p_value', 1.0):.4f}"
        )
        return Citation(
            citation_id=record.experiment_id,
            citation_type="experiment",
            description=desc,
            sha256_hash=record.config_sha256 or record.git_commit_hash or "0" * 64,
            metrics_snapshot=dict(record.metrics),
        )
