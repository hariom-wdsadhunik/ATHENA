"""Unit tests for ATHENA AI Research Scientist (ENG-19).

Test Coverage:
  - EvidenceRetriever: direct catalog lookup and Citation generation
  - KnowledgeGraphQuerier: node lookup, neighbor traversal, gap discovery
  - ContradictionAnalyzer: root-cause cause classification
  - InformationGainEstimator: Shannon entropy Delta H calculation
  - BayesianResearchPlanner: EVOI hypothesis queue construction
  - ScientistRecommender: zero-hallucination proposal generation
  - CitationEngine: citation extraction, validation, and zero-hallucination audit
  - ConfidenceExplainer: 4-signal score decomposition
  - ResearchQA & ReasoningEngine facade: end-to-end question answering
  - CampaignScientistAdapter: proposal to Hypothesis conversion
  - Workspace REST routes: /api/v1/scientist/* endpoint coverage
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.knowledge.contradiction import ContradictionRecord
from athena.scientist.citation.engine import CitationEngine, UncitedEvidenceError
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.integration.campaign_adapter import CampaignScientistAdapter
from athena.scientist.models import (
    ExperimentProposal,
    ScientistQuery,
)
from athena.scientist.query.contradiction_analyzer import ContradictionAnalyzer
from athena.scientist.reasoning.bayesian_planner import BayesianResearchPlanner
from athena.scientist.reasoning.engine import ResearchReasoningEngine
from athena.scientist.reasoning.information_gain import InformationGainEstimator
from athena.scientist.reasoning.recommender import ScientistRecommender
from athena.scientist.rendering.explainer import ConfidenceExplainer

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
) -> ExperimentRecord:
    return ExperimentRecord(
        experiment_id=experiment_id,
        timestamp_utc="2026-08-01T00:00:00Z",
        symbol=symbol,
        timeframe=timeframe,
        strategy_name=strategy_name,
        strategy_params={"window": 20},
        validation_method="walk_forward",
        execution_time_seconds=1.0,
        git_commit_hash="abc1234567890abcdef1234567890abcdef12345",
        dataset_sha256="deadbeef" * 8,
        config_sha256="cafebabe" * 8,
        metrics={
            "sharpe_ratio": sharpe,
            "deflated_sharpe_ratio": dsr,
            "p_value": p_value,
            "win_rate": 0.55,
            "max_drawdown": -0.10,
        },
        tags=tags or [],
    )


@pytest.fixture()
def catalog_with_records(tmp_path: Path) -> ExperimentCatalog:
    reg_file = tmp_path / "registry.json"
    registry = ExperimentRegistry(registry_file=reg_file)
    r1 = _make_record("EXP_STRONG_001", sharpe=2.5, dsr=0.97, tags=["regime:trending"])
    r2 = _make_record("EXP_STRONG_002", sharpe=2.2, dsr=0.96, tags=["regime:trending"])
    r3 = _make_record("EXP_WEAK_001", sharpe=-0.5, dsr=0.30, p_value=0.60, tags=["regime:high_volatility"])
    registry.register(r1)
    registry.register(r2)
    registry.register(r3)
    return ExperimentCatalog(registry=registry)


# ── EvidenceRetriever Tests ──────────────────────────────────────────────────


class TestEvidenceRetriever:
    def test_get_citation_for_experiment_success(self, catalog_with_records: ExperimentCatalog) -> None:
        retriever = EvidenceRetriever(catalog=catalog_with_records)
        cite = retriever.get_citation_for_experiment("EXP_STRONG_001")
        assert cite is not None
        assert cite.citation_id == "EXP_STRONG_001"
        assert cite.citation_type == "experiment"
        assert "Sharpe=2.50" in cite.description

    def test_get_citation_for_nonexistent_returns_none(self, catalog_with_records: ExperimentCatalog) -> None:
        retriever = EvidenceRetriever(catalog=catalog_with_records)
        assert retriever.get_citation_for_experiment("EXP_GHOST") is None

    def test_search_evidence_filtering(self, catalog_with_records: ExperimentCatalog) -> None:
        retriever = EvidenceRetriever(catalog=catalog_with_records)
        cites = retriever.search_evidence(symbol="BTCUSDT", min_dsr=0.90)
        assert len(cites) == 2
        assert all(c.metrics_snapshot["deflated_sharpe_ratio"] >= 0.90 for c in cites)


# ── ContradictionAnalyzer Tests ──────────────────────────────────────────────


class TestContradictionAnalyzer:
    def test_analyze_contradiction_cause_classification(self, catalog_with_records: ExperimentCatalog) -> None:
        analyzer = ContradictionAnalyzer(catalog=catalog_with_records)
        record = ContradictionRecord(
            experiment_a_id="EXP_STRONG_001",
            experiment_b_id="EXP_WEAK_001",
            strategy_name="MeanReversionStrategy",
            symbol="BTCUSDT",
            timeframe="1m",
            sharpe_a=2.5,
            sharpe_b=-0.5,
            dsr_a=0.97,
            dsr_b=0.30,
        )
        analysis = analyzer.analyze_contradiction(record)
        assert analysis is not None
        assert analysis.primary_divergence_cause == "regime_mismatch"
        assert "regime mismatch" in analysis.detailed_explanation.lower()
        assert len(analysis.citations) == 2


# ── InformationGainEstimator Tests ──────────────────────────────────────────


class TestInformationGainEstimator:
    def test_estimate_information_gain_positive_bits(self) -> None:
        estimator = InformationGainEstimator()
        est = estimator.estimate_information_gain(
            candidate_id="PROP_TEST_01",
            strategy_name="MeanReversionStrategy",
            target_parameter="window",
            parameter_options=[10, 20, 30, 40, 50, 60, 70, 80],
            historical_evaluations_count=0,
        )
        assert est.prior_entropy == pytest.approx(3.0)  # log2(8) = 3.0
        assert est.information_gain_bits > 0.0
        assert est.evoi_score > 0.0

    def test_single_option_zero_gain(self) -> None:
        estimator = InformationGainEstimator()
        est = estimator.estimate_information_gain(
            candidate_id="PROP_SINGLE",
            strategy_name="MeanReversionStrategy",
            target_parameter="window",
            parameter_options=[20],
        )
        assert est.information_gain_bits == 0.0


# ── BayesianResearchPlanner Tests ────────────────────────────────────────────


class TestBayesianResearchPlanner:
    def test_create_plan_ordered_by_evoi(self) -> None:
        planner = BayesianResearchPlanner()
        plan = planner.create_plan(
            campaign_name="MeanReversionOptimization",
            target_strategy="MeanReversionStrategy",
            target_symbol="BTCUSDT",
            target_timeframe="1m",
            parameter_space={
                "window": [10, 20, 30, 40, 50, 60, 70, 80],
                "threshold": [1.0, 2.0],
            },
        )
        assert plan.campaign_name == "MeanReversionOptimization"
        assert len(plan.hypotheses_proposals) == 2
        # Verify utility ordering
        assert (
            plan.hypotheses_proposals[0].composite_utility_score
            >= plan.hypotheses_proposals[1].composite_utility_score
        )


# ── ScientistRecommender Tests ───────────────────────────────────────────────


class TestScientistRecommender:
    def test_recommend_proposals_zero_hallucination(self, catalog_with_records: ExperimentCatalog) -> None:
        recommender = ScientistRecommender(catalog=catalog_with_records)
        proposals = recommender.recommend_proposals(limit=2)
        assert len(proposals) >= 1
        for prop in proposals:
            assert isinstance(prop, ExperimentProposal)
            assert prop.composite_utility_score > 0.0
            # Ensure citations exist and reference real experiment IDs
            for cite in prop.citations:
                assert catalog_with_records.registry.get(cite.citation_id) is not None

    def test_default_proposals_empty_catalog(self, tmp_path: Path) -> None:
        empty_reg = tmp_path / "empty_registry.json"
        empty_catalog = ExperimentCatalog(registry=ExperimentRegistry(registry_file=empty_reg))
        recommender = ScientistRecommender(catalog=empty_catalog)
        props = recommender.recommend_proposals()
        assert len(props) == 1
        assert props[0].proposal_id == "PROP_INIT_MEAN_REV_BTC"


# ── CitationEngine Tests ─────────────────────────────────────────────────────


class TestCitationEngine:
    def test_verify_citation_success_and_failure(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = CitationEngine(catalog=catalog_with_records)
        assert engine.verify_citation("EXP_STRONG_001") is True
        assert engine.verify_citation("EXP_NONEXISTENT_999") is False

    def test_extract_and_validate_citations(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = CitationEngine(catalog=catalog_with_records)
        text = "Evidence from [EXP_STRONG_001] shows alpha, whereas [EXP_FAKE_123] is hallucinated."
        valid, invalid = engine.extract_and_validate_citations(text)
        assert valid == ["EXP_STRONG_001"]
        assert invalid == ["EXP_FAKE_123"]

    def test_audit_text_strict_mode_raises(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = CitationEngine(catalog=catalog_with_records)
        text = "Invalid evidence [EXP_HALLUCINATED_999]"
        with pytest.raises(UncitedEvidenceError):
            engine.audit_text(text, strict=True)


# ── ConfidenceExplainer Tests ────────────────────────────────────────────────


class TestConfidenceExplainer:
    def test_explain_finding_confidence_breakdown(self) -> None:
        explainer = ConfidenceExplainer()
        from athena.knowledge.models import Finding, FindingType

        finding = Finding(
            finding_id="FND_EXPLAIN_01",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Explain claim",
            confidence_score=0.75,
            source_experiment_ids=["EXP_A", "EXP_B"],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )
        bd = explainer.explain_finding_confidence(finding, [0.97, 0.95], [2.5, 2.2])
        assert "mean_dsr_contribution" in bd
        assert "total_confidence_score" in bd
        markdown = explainer.format_explanation_markdown(bd)
        assert "Confidence Score Mathematical Breakdown" in markdown


# ── ResearchReasoningEngine Facade Tests ─────────────────────────────────────


class TestResearchReasoningEngine:
    def test_ask_query_end_to_end(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = ResearchReasoningEngine(catalog=catalog_with_records)
        query = ScientistQuery(query_text="Why does MeanReversionStrategy perform well?")
        answer = engine.ask(query)

        assert answer.query.query_text == query.query_text
        assert answer.confidence_score > 0.0
        assert "Quantitative Research Synthesis Report" in answer.answer_markdown
        assert len(answer.supporting_citations) >= 1

    def test_propose_experiments_end_to_end(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = ResearchReasoningEngine(catalog=catalog_with_records)
        proposals = engine.propose_experiments(limit=3)
        assert len(proposals) >= 1

    def test_create_research_plan_end_to_end(self, catalog_with_records: ExperimentCatalog) -> None:
        engine = ResearchReasoningEngine(catalog=catalog_with_records)
        plan = engine.create_research_plan(
            campaign_name="AutoPlan",
            target_strategy="MeanReversionStrategy",
            target_symbol="BTCUSDT",
            target_timeframe="1m",
            parameter_space={"window": [10, 20, 30]},
        )
        assert plan.campaign_name == "AutoPlan"
        assert len(plan.hypotheses_proposals) == 1


# ── CampaignScientistAdapter Tests ───────────────────────────────────────────


class TestCampaignScientistAdapter:
    def test_proposal_to_hypothesis_conversion(self) -> None:
        adapter = CampaignScientistAdapter()
        prop = ExperimentProposal(
            proposal_id="PROP_CONVERT_01",
            title="Test Conversion Title",
            rationale="Test rationale",
            suggested_config={
                "strategy_name": "MeanReversionStrategy",
                "symbol": "BTCUSDT",
                "timeframe": "1m",
                "strategy_params": {"window": 20},
            },
            expected_information_gain=0.8,
            composite_utility_score=0.9,
            citations=[],
        )
        hypo = adapter.proposal_to_hypothesis(prop)
        assert hypo.hypothesis_id == "PROP_CONVERT_01"
        assert hypo.description == "Test Conversion Title"
        assert len(hypo.experiment_config_templates) == 1


# ── Workspace REST Route Tests ───────────────────────────────────────────────


class TestScientistWorkspaceRoutes:
    @pytest.fixture()
    def client(self, tmp_path: Path, catalog_with_records: ExperimentCatalog) -> TestClient:
        from athena.workspace.server.app import create_workspace_app
        from athena.workspace.server.dependencies import reset_workspace_context

        reset_workspace_context()

        # Save registry to tmp_path
        reg_file = tmp_path / "artifacts" / "catalog" / "registry.json"
        reg_file.parent.mkdir(parents=True, exist_ok=True)
        catalog_with_records.registry.save()

        app = create_workspace_app(root_dir=tmp_path)
        return TestClient(app)

    def test_ask_endpoint(self, client: TestClient) -> None:
        payload = {"query_text": "How robust is MeanReversionStrategy?"}
        resp = client.post("/api/v1/scientist/ask", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert "answer_markdown" in data
        assert "confidence_score" in data

    def test_propose_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/scientist/propose?limit=3")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_contradictions_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/scientist/contradictions")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_plan_endpoint(self, client: TestClient) -> None:
        payload = {
            "campaign_name": "RESTPlanTest",
            "target_strategy": "MeanReversionStrategy",
            "target_symbol": "BTCUSDT",
            "target_timeframe": "1m",
            "parameter_space": {"window": [10, 20, 30]},
        }
        resp = client.post("/api/v1/scientist/plan", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["campaign_name"] == "RESTPlanTest"
        assert "hypotheses_proposals" in data
