"""KnowledgeEngine — Master facade for the ATHENA Research Knowledge Engine.

Orchestrates the complete knowledge synthesis pipeline:
1. Load all ExperimentRecords from ExperimentCatalog.
2. Run FindingExtractor over all records.
3. Aggregate Bayesian evidence per Finding via EvidenceAggregator.
4. Detect contradictions via ContradictionDetector and enrich findings.
5. Score final confidence for each Finding via ConfidenceScorer.
6. Build and persist the ResearchKnowledgeGraph.
7. Persist findings.json and contradictions.json to artifact storage.

No look-ahead bias. All inputs are completed experiment records.
All synthesis is deterministic given the same input catalog.
Evidence always links back to source experiment_ids.
"""

import json
from pathlib import Path

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.knowledge.aggregator import EvidenceAggregator
from athena.knowledge.confidence import ConfidenceScorer
from athena.knowledge.contradiction import ContradictionDetector, ContradictionRecord
from athena.knowledge.extractor import FindingExtractor
from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import Finding, KnowledgeGraphSummary


class KnowledgeEngine:
    """Facade orchestrating the full Research Knowledge synthesis pipeline.

    Usage:
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=Path("artifacts/knowledge"))
        engine.build()
        findings = engine.get_findings()
        graph = engine.get_graph()
    """

    def __init__(
        self,
        catalog: ExperimentCatalog,
        artifact_dir: Path = Path("artifacts/knowledge"),
        prior_probability: float = 0.50,
    ) -> None:
        self.catalog = catalog
        self.artifact_dir = artifact_dir
        self._findings: list[Finding] = []
        self._contradictions: list[ContradictionRecord] = []
        self._graph = ResearchKnowledgeGraph()
        self._built: bool = False

        self._extractor = FindingExtractor()
        self._aggregator = EvidenceAggregator(prior_probability=prior_probability)
        self._contradiction_detector = ContradictionDetector()
        self._scorer = ConfidenceScorer()

    def build(self) -> KnowledgeGraphSummary:
        """Execute the full knowledge synthesis pipeline and persist outputs.

        Returns:
            KnowledgeGraphSummary: High-level topology metrics of the knowledge graph.
        """
        # Step 1: Load all experiment records
        all_records: list[ExperimentRecord] = self.catalog.registry.list_records()
        records_by_id: dict[str, ExperimentRecord] = {
            r.experiment_id: r for r in all_records
        }

        # Step 2: Extract raw findings from all records
        raw_findings = self._extractor.extract_all(all_records)

        # Step 3: Aggregate Bayesian evidence per finding
        aggregated = [
            self._aggregator.aggregate(f, records_by_id) for f in raw_findings
        ]

        # Step 4: Detect contradictions
        self._contradictions = self._contradiction_detector.detect(all_records)

        # Step 5: Enrich findings with contradiction cross-references
        enriched = self._contradiction_detector.enrich_findings(
            aggregated, self._contradictions
        )

        # Step 6: Score final confidence for each finding
        self._findings = self._scorer.score_all(enriched, records_by_id)

        # Step 7: Build knowledge graph
        self._graph = ResearchKnowledgeGraph()
        self._graph.build_from_findings(self._findings)

        # Step 8: Persist all artifacts
        self._persist()
        self._built = True

        return self._graph.summary()

    def _persist(self) -> None:
        """Persist findings, contradictions, and graph to the artifact directory."""
        self.artifact_dir.mkdir(parents=True, exist_ok=True)

        # findings.json
        findings_path = self.artifact_dir / "findings.json"
        findings_path.write_text(
            json.dumps(
                [f.model_dump() for f in self._findings],
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

        # contradictions.json
        contradictions_path = self.artifact_dir / "contradictions.json"
        contradictions_path.write_text(
            json.dumps(
                [c.to_dict() for c in self._contradictions],
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

        # graph.json
        self._graph.save(self.artifact_dir / "graph.json")

    # ── Query Interface ──────────────────────────────────────────────────────

    def get_findings(self) -> list[Finding]:
        """Return synthesized research findings after build()."""
        return list(self._findings)

    def get_contradictions(self) -> list[ContradictionRecord]:
        """Return contradiction register after build()."""
        return list(self._contradictions)

    def get_graph(self) -> ResearchKnowledgeGraph:
        """Return the populated ResearchKnowledgeGraph after build()."""
        return self._graph

    def search(self, query: str) -> list[Finding]:
        """Search findings and graph nodes by substring query.

        Returns findings whose claims contain the query string (case-insensitive).
        """
        q_lower = query.lower()
        return [f for f in self._findings if q_lower in f.claim.lower()]

    def get_summary(self) -> KnowledgeGraphSummary | None:
        """Return graph summary if knowledge has been built."""
        if not self._built:
            return None
        return self._graph.summary()
