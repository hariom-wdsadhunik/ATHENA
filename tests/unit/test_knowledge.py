"""Unit tests for ATHENA Research Knowledge Engine (ENG-18).

Test Coverage:
  - FindingExtractor: extraction across all 4 domains
  - EvidenceAggregator: Bayesian conviction update
  - ContradictionDetector: contradiction detection and finding enrichment
  - ConfidenceScorer: deterministic confidence score calculation
  - ResearchKnowledgeGraph: node/edge construction, serialisation, search
  - KnowledgeEngine: full end-to-end pipeline with catalog mock
  - Workspace REST routes: /api/v1/knowledge/* endpoint coverage
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.knowledge.aggregator import EvidenceAggregator
from athena.knowledge.confidence import ConfidenceScorer
from athena.knowledge.contradiction import ContradictionDetector
from athena.knowledge.engine import KnowledgeEngine
from athena.knowledge.extractor import FindingExtractor
from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import (
    Finding,
    FindingType,
)

# ── Fixtures ─────────────────────────────────────────────────────────────────


def _make_record(
    experiment_id: str,
    strategy_name: str = "MeanReversionStrategy",
    symbol: str = "BTCUSDT",
    timeframe: str = "1m",
    sharpe: float = 2.0,
    dsr: float = 0.97,
    p_value: float = 0.02,
    tags: list[str] | None = None,
    extra_metrics: dict[str, float] | None = None,
) -> ExperimentRecord:
    metrics: dict[str, float] = {
        "sharpe_ratio": sharpe,
        "deflated_sharpe_ratio": dsr,
        "p_value": p_value,
        "win_rate": 0.55,
        "max_drawdown": -0.10,
    }
    if extra_metrics:
        metrics.update(extra_metrics)
    return ExperimentRecord(
        experiment_id=experiment_id,
        timestamp_utc="2026-08-01T00:00:00Z",
        symbol=symbol,
        timeframe=timeframe,
        strategy_name=strategy_name,
        strategy_params={"window": 20},
        validation_method="walk_forward",
        execution_time_seconds=1.0,
        git_commit_hash="abc123",
        dataset_sha256="deadbeef",
        config_sha256="cafebabe",
        metrics=metrics,
        tags=tags or [],
    )


@pytest.fixture()
def strong_record() -> ExperimentRecord:
    return _make_record("EXP_STRONG_001", sharpe=2.5, dsr=0.97)


@pytest.fixture()
def weak_record() -> ExperimentRecord:
    return _make_record("EXP_WEAK_001", sharpe=-0.5, dsr=0.30, p_value=0.60)


@pytest.fixture()
def sample_records(strong_record: ExperimentRecord, weak_record: ExperimentRecord) -> list[ExperimentRecord]:
    return [
        strong_record,
        _make_record("EXP_STRONG_002", sharpe=2.2, dsr=0.96),
        _make_record("EXP_STRONG_003", sharpe=1.8, dsr=0.95),
        weak_record,
    ]


# ── FindingExtractor ─────────────────────────────────────────────────────────


class TestFindingExtractor:
    def test_extracts_strategy_alpha_findings(self, sample_records: list[ExperimentRecord]) -> None:
        extractor = FindingExtractor()
        findings = extractor.extract_strategy_alpha(sample_records)
        assert len(findings) >= 1
        finding = findings[0]
        assert finding.finding_type == FindingType.STRATEGY_ALPHA
        assert len(finding.source_experiment_ids) >= 1
        assert "EXP_STRONG_001" in finding.source_experiment_ids
        # Weak record should NOT be in supporting IDs
        assert "EXP_WEAK_001" not in finding.source_experiment_ids

    def test_extracts_feature_importance_findings(self) -> None:
        records = [
            _make_record("EXP_FEAT_001", extra_metrics={"importance_frac_diff_0.4": 0.25}),
            _make_record("EXP_FEAT_002", extra_metrics={"importance_frac_diff_0.4": 0.30}),
        ]
        extractor = FindingExtractor()
        findings = extractor.extract_feature_importance(records)
        assert len(findings) == 1
        assert findings[0].finding_type == FindingType.FEATURE_IMPORTANCE
        assert "frac_diff_0.4" in findings[0].claim

    def test_feature_below_threshold_not_extracted(self) -> None:
        records = [
            _make_record("EXP_FEAT_LOW", extra_metrics={"importance_frac_diff_0.4": 0.05}),
        ]
        extractor = FindingExtractor()
        findings = extractor.extract_feature_importance(records)
        assert len(findings) == 0

    def test_extracts_parameter_stability_findings(self) -> None:
        # Three experiments on same strategy with very similar Sharpe ratios
        records = [
            _make_record("EXP_STAB_001", sharpe=2.0),
            _make_record("EXP_STAB_002", sharpe=2.05),
            _make_record("EXP_STAB_003", sharpe=1.98),
        ]
        extractor = FindingExtractor()
        findings = extractor.extract_parameter_stability(records)
        assert len(findings) >= 1
        assert findings[0].finding_type == FindingType.PARAMETER_STABILITY

    def test_extracts_market_regime_findings(self) -> None:
        records = [
            _make_record("EXP_REGIME_001", sharpe=2.0, tags=["regime:high_volatility"]),
            _make_record("EXP_REGIME_002", sharpe=1.8, tags=["regime:high_volatility"]),
        ]
        extractor = FindingExtractor()
        findings = extractor.extract_market_regime_effects(records)
        assert len(findings) == 1
        assert findings[0].finding_type == FindingType.MARKET_REGIME_EFFECT
        assert "high_volatility" in findings[0].claim

    def test_extract_all_runs_all_pipelines(self, sample_records: list[ExperimentRecord]) -> None:
        extractor = FindingExtractor()
        # Add a feature importance metric to ensure all pipelines fire
        records_with_feat = [
            _make_record("EXP_ALLPIPE_01", sharpe=2.5, dsr=0.97, extra_metrics={"importance_zscore_20": 0.20}),
            _make_record("EXP_ALLPIPE_02", sharpe=2.2, dsr=0.96, extra_metrics={"importance_zscore_20": 0.22}),
            _make_record("EXP_ALLPIPE_03", sharpe=2.1, dsr=0.95, extra_metrics={"importance_zscore_20": 0.18}),
        ]
        all_findings = extractor.extract_all(records_with_feat)
        finding_types = {f.finding_type for f in all_findings}
        # Should contain STRATEGY_ALPHA, FEATURE_IMPORTANCE, PARAMETER_STABILITY at minimum
        assert FindingType.STRATEGY_ALPHA in finding_types
        assert FindingType.FEATURE_IMPORTANCE in finding_types

    def test_finding_ids_are_unique(self, sample_records: list[ExperimentRecord]) -> None:
        extractor = FindingExtractor()
        findings = extractor.extract_all(sample_records)
        ids = [f.finding_id for f in findings]
        assert len(ids) == len(set(ids))

    def test_source_experiment_ids_immutable_backlinks(self, sample_records: list[ExperimentRecord]) -> None:
        extractor = FindingExtractor()
        findings = extractor.extract_all(sample_records)
        for finding in findings:
            for exp_id in finding.source_experiment_ids:
                assert isinstance(exp_id, str)
                assert len(exp_id) > 0


# ── EvidenceAggregator ───────────────────────────────────────────────────────


class TestEvidenceAggregator:
    def test_strong_evidence_increases_bayes_factor(self, strong_record: ExperimentRecord) -> None:
        aggregator = EvidenceAggregator()
        finding = Finding(
            finding_id="FND_TEST_0001",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Test claim",
            source_experiment_ids=[strong_record.experiment_id],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        updated = aggregator.aggregate(finding, {strong_record.experiment_id: strong_record})
        assert updated.bayes_factor_aggregate > 1.0

    def test_weak_evidence_reduces_bayes_factor(self, weak_record: ExperimentRecord) -> None:
        aggregator = EvidenceAggregator()
        finding = Finding(
            finding_id="FND_TEST_0002",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Weak claim",
            source_experiment_ids=[weak_record.experiment_id],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        updated = aggregator.aggregate(finding, {weak_record.experiment_id: weak_record})
        assert updated.bayes_factor_aggregate < 1.0

    def test_missing_experiment_ids_skipped_gracefully(self) -> None:
        aggregator = EvidenceAggregator()
        finding = Finding(
            finding_id="FND_TEST_0003",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Missing claim",
            source_experiment_ids=["EXP_DOES_NOT_EXIST"],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        updated = aggregator.aggregate(finding, {})
        # No crash; bayes factor remains default 1.0 (no experiments found)
        assert updated.bayes_factor_aggregate > 0.0

    def test_invalid_prior_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="prior_probability"):
            EvidenceAggregator(prior_probability=0.0)
        with pytest.raises(ValueError, match="prior_probability"):
            EvidenceAggregator(prior_probability=1.0)


# ── ContradictionDetector ────────────────────────────────────────────────────


class TestContradictionDetector:
    def test_detects_contradiction_between_strong_and_weak(
        self, strong_record: ExperimentRecord, weak_record: ExperimentRecord
    ) -> None:
        detector = ContradictionDetector()
        contradictions = detector.detect([strong_record, weak_record])
        assert len(contradictions) == 1
        c = contradictions[0]
        assert c.experiment_a_id == strong_record.experiment_id
        assert c.experiment_b_id == weak_record.experiment_id
        assert c.strategy_name == "MeanReversionStrategy"

    def test_no_contradiction_when_same_direction(self) -> None:
        records = [
            _make_record("EXP_A", sharpe=2.0, dsr=0.97),
            _make_record("EXP_B", sharpe=1.8, dsr=0.95),
        ]
        detector = ContradictionDetector()
        contradictions = detector.detect(records)
        assert len(contradictions) == 0

    def test_different_strategy_no_contradiction(
        self, strong_record: ExperimentRecord
    ) -> None:
        weak_different_strategy = _make_record(
            "EXP_OTHER", strategy_name="TrendFollowingStrategy", sharpe=-0.5, dsr=0.30
        )
        detector = ContradictionDetector()
        contradictions = detector.detect([strong_record, weak_different_strategy])
        assert len(contradictions) == 0

    def test_enrich_findings_annotates_contradicting_ids(
        self, strong_record: ExperimentRecord, weak_record: ExperimentRecord
    ) -> None:
        detector = ContradictionDetector()
        contradictions = detector.detect([strong_record, weak_record])

        finding = Finding(
            finding_id="FND_ENRICH_001",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Alpha claim",
            source_experiment_ids=[strong_record.experiment_id],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        enriched = detector.enrich_findings([finding], contradictions)
        assert len(enriched) == 1
        assert weak_record.experiment_id in enriched[0].contradicting_experiment_ids


# ── ConfidenceScorer ─────────────────────────────────────────────────────────


class TestConfidenceScorer:
    def test_high_confidence_for_strong_experiments(self, sample_records: list[ExperimentRecord]) -> None:
        strong_only = [r for r in sample_records if "STRONG" in r.experiment_id]
        extractor = FindingExtractor()
        findings = extractor.extract_strategy_alpha(strong_only)
        assert len(findings) >= 1

        records_by_id = {r.experiment_id: r for r in strong_only}
        scorer = ConfidenceScorer()
        scored = scorer.score_all(findings, records_by_id)
        assert all(0.0 <= f.confidence_score <= 1.0 for f in scored)
        # Strong experiments (DSR ~0.97) with low variance should yield decent confidence
        assert scored[0].confidence_score > 0.30

    def test_zero_source_records_yields_zero_confidence(self) -> None:
        finding = Finding(
            finding_id="FND_ZERO",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Zero claim",
            source_experiment_ids=["EXP_GHOST"],  # not in records_by_id
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        scorer = ConfidenceScorer()
        scored = scorer.score(finding, {})
        assert scored.confidence_score == 0.0

    def test_deterministic_for_same_inputs(self, sample_records: list[ExperimentRecord]) -> None:
        extractor = FindingExtractor()
        findings = extractor.extract_strategy_alpha(sample_records)
        records_by_id = {r.experiment_id: r for r in sample_records}
        scorer = ConfidenceScorer()
        scored_a = scorer.score_all(findings, records_by_id)
        scored_b = scorer.score_all(findings, records_by_id)
        for a, b in zip(scored_a, scored_b, strict=True):
            assert a.confidence_score == pytest.approx(b.confidence_score)


# ── ResearchKnowledgeGraph ───────────────────────────────────────────────────


class TestResearchKnowledgeGraph:
    def _make_finding(self, fid: str, exp_ids: list[str]) -> Finding:
        return Finding(
            finding_id=fid,
            finding_type=FindingType.STRATEGY_ALPHA,
            claim=f"Test claim for {fid}",
            source_experiment_ids=exp_ids,
            contradicting_experiment_ids=[],
            confidence_score=0.75,
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )

    def test_build_creates_expected_nodes_and_edges(self) -> None:
        finding = self._make_finding("FND_G_001", ["EXP_A", "EXP_B"])
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])

        node_ids = {n.node_id for n in graph.nodes()}
        assert "finding:FND_G_001" in node_ids
        assert "experiment:EXP_A" in node_ids
        assert "experiment:EXP_B" in node_ids

        supported_by_edges = [e for e in graph.edges() if e.relation_type == "SUPPORTED_BY"]
        assert len(supported_by_edges) == 2

    def test_contradiction_edges_added_correctly(self) -> None:
        finding = Finding(
            finding_id="FND_CONTRA",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Contra claim",
            source_experiment_ids=["EXP_S1"],
            contradicting_experiment_ids=["EXP_W1"],
            confidence_score=0.60,
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])
        contra_edges = graph.get_contradictions_edges()
        assert len(contra_edges) == 1
        assert contra_edges[0].relation_type == "CONTRADICTED_BY"

    def test_search_nodes_returns_matching(self) -> None:
        finding = self._make_finding("FND_SEARCHME", ["EXP_X"])
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])
        results = graph.search_nodes("FND_SEARCHME")
        assert len(results) >= 1

    def test_summary_metrics_correct(self) -> None:
        finding = self._make_finding("FND_SUM", ["EXP_C", "EXP_D"])
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])
        summary = graph.summary()
        assert summary.total_nodes == 3  # 1 finding + 2 experiments
        assert summary.total_edges == 2  # 2 SUPPORTED_BY edges
        assert summary.findings_count == 1

    def test_json_serialization_round_trip(self, tmp_path: Path) -> None:
        finding = self._make_finding("FND_SERIAL", ["EXP_E", "EXP_F"])
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])

        json_path = tmp_path / "graph.json"
        graph.save(json_path)
        assert json_path.exists()

        loaded_graph = ResearchKnowledgeGraph.load(json_path)
        assert loaded_graph.summary().total_nodes == graph.summary().total_nodes
        assert loaded_graph.summary().total_edges == graph.summary().total_edges

    def test_to_dict_structure(self) -> None:
        finding = self._make_finding("FND_DICT", ["EXP_G"])
        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])
        d = graph.to_dict()
        assert "nodes" in d
        assert "edges" in d
        assert isinstance(d["nodes"], list)
        assert isinstance(d["edges"], list)


# ── KnowledgeEngine End-to-End ───────────────────────────────────────────────


class TestKnowledgeEngineEndToEnd:
    def _build_catalog(self, records: list[ExperimentRecord]) -> ExperimentCatalog:
        registry = ExperimentRegistry()
        for r in records:
            registry.register(r)
        return ExperimentCatalog(registry=registry)

    def test_build_produces_findings_and_graph(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        summary = engine.build()

        assert summary.total_nodes >= 1
        assert summary.findings_count >= 1

        # Artifact files must exist
        assert (tmp_path / "knowledge" / "findings.json").exists()
        assert (tmp_path / "knowledge" / "graph.json").exists()
        assert (tmp_path / "knowledge" / "contradictions.json").exists()

    def test_build_findings_have_valid_confidence_scores(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        engine.build()

        for finding in engine.get_findings():
            assert 0.0 <= finding.confidence_score <= 1.0

    def test_contradictions_detected_in_mixed_catalog(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        engine.build()
        contradictions = engine.get_contradictions()
        # sample_records contains both strong (DSR 0.97) and weak (DSR 0.30) records
        assert len(contradictions) >= 1

    def test_search_returns_relevant_findings(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        engine.build()
        results = engine.search("MeanReversionStrategy")
        assert len(results) >= 1
        for r in results:
            assert "MeanReversionStrategy" in r.claim

    def test_search_returns_empty_for_no_match(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        engine.build()
        results = engine.search("NONEXISTENT_STRATEGY_XYZ_999")
        assert results == []

    def test_get_summary_returns_none_before_build(self, tmp_path: Path) -> None:
        registry = ExperimentRegistry()
        catalog = ExperimentCatalog(registry=registry)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        assert engine.get_summary() is None

    def test_persisted_findings_json_valid(
        self, sample_records: list[ExperimentRecord], tmp_path: Path
    ) -> None:
        catalog = self._build_catalog(sample_records)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        engine.build()

        findings_path = tmp_path / "knowledge" / "findings.json"
        data = json.loads(findings_path.read_text())
        assert isinstance(data, list)
        for entry in data:
            assert "finding_id" in entry
            assert "source_experiment_ids" in entry
            assert isinstance(entry["source_experiment_ids"], list)

    def test_build_with_empty_catalog_produces_empty_graph(self, tmp_path: Path) -> None:
        registry = ExperimentRegistry()
        catalog = ExperimentCatalog(registry=registry)
        engine = KnowledgeEngine(catalog=catalog, artifact_dir=tmp_path / "knowledge")
        summary = engine.build()
        assert summary.total_nodes == 0
        assert summary.findings_count == 0


# ── Workspace REST Routes ────────────────────────────────────────────────────


class TestKnowledgeWorkspaceRoutes:
    """Tests for /api/v1/knowledge/* REST endpoints."""

    @pytest.fixture()
    def knowledge_root(self, tmp_path: Path, sample_records: list[ExperimentRecord]) -> Path:
        """Build knowledge artifacts into tmp_path and return the root."""
        registry = ExperimentRegistry()
        for r in sample_records:
            registry.register(r)
        catalog = ExperimentCatalog(registry=registry)
        engine = KnowledgeEngine(
            catalog=catalog,
            artifact_dir=tmp_path / "artifacts" / "knowledge",
        )
        engine.build()
        return tmp_path

    @pytest.fixture()
    def client(self, knowledge_root: Path) -> TestClient:
        from athena.workspace.server.app import create_workspace_app
        server_app = create_workspace_app(root_dir=knowledge_root)
        return TestClient(server_app)

    def test_list_findings_returns_list(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/findings")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_get_graph_returns_nodes_and_edges(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/graph")
        assert resp.status_code == 200
        data = resp.json()
        assert "nodes" in data
        assert "edges" in data

    def test_list_contradictions_returns_list(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/contradictions")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_search_returns_matching_findings(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/search?q=MeanReversionStrategy")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_search_empty_results_for_garbage_query(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/search?q=XXXX_NOEXIST_9999")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_get_summary_returns_metrics(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_nodes" in data
        assert "total_edges" in data
        assert "findings_count" in data
        assert "contradictions_count" in data

    def test_findings_empty_when_no_knowledge_dir(self, tmp_path: Path) -> None:
        """Routes should return empty lists when no knowledge artifacts exist."""
        from athena.workspace.server.app import create_workspace_app
        from athena.workspace.server.dependencies import reset_workspace_context

        reset_workspace_context()
        empty_dir = tmp_path / "empty_workspace"
        empty_dir.mkdir()
        app = create_workspace_app(root_dir=empty_dir)
        client = TestClient(app)
        assert client.get("/api/v1/knowledge/findings").json() == []
        assert client.get("/api/v1/knowledge/contradictions").json() == []
        assert client.get("/api/v1/knowledge/graph").json() == {"nodes": [], "edges": []}
        reset_workspace_context()
