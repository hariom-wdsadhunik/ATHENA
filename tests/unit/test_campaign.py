"""Unit tests for ATHENA ENG-17 Real Research Campaign Framework."""

from pathlib import Path

from fastapi.testclient import TestClient

from athena.campaign.duplicates import DuplicateExperimentDetector
from athena.campaign.engine import CampaignEngine
from athena.campaign.evidence import BayesianEvidenceAccumulator
from athena.campaign.ledger import CampaignLedger
from athena.campaign.models import (
    CampaignConfig,
    CampaignState,
    Hypothesis,
    HypothesisStatus,
    ResearchQuestion,
)
from athena.campaign.notebook import ResearchNotebookGenerator
from athena.campaign.scheduler import CampaignScheduler
from athena.catalog.catalog import ExperimentCatalog
from athena.workspace.server.app import create_workspace_app


class TestCampaignModels:
    """Test campaign data structures and Pydantic models."""

    def test_campaign_models_instantiation(self) -> None:
        q = ResearchQuestion(question_id="Q_01", text="Does momentum work?", target_asset_class="crypto")
        h1 = Hypothesis(
            hypothesis_id="HYP_01",
            parent_question_id="Q_01",
            description="BTC momentum alpha",
            prior_probability=0.50,
            dependent_hypothesis_ids=["HYP_02"],
        )
        h2 = Hypothesis(
            hypothesis_id="HYP_02",
            parent_question_id="Q_01",
            description="ETH momentum alpha",
            prior_probability=0.50,
        )

        cfg = CampaignConfig(
            campaign_id="CMP_TEST_01",
            name="Test Campaign",
            questions=[q],
            hypotheses=[h1, h2],
        )

        assert cfg.campaign_id == "CMP_TEST_01"
        assert len(cfg.hypotheses) == 2
        assert cfg.hypotheses[0].dependent_hypothesis_ids == ["HYP_02"]


class TestBayesianEvidenceAccumulator:
    """Test Bayesian evidence accumulation engine."""

    def test_evidence_update_positive(self) -> None:
        acc = BayesianEvidenceAccumulator()
        h = Hypothesis(
            hypothesis_id="HYP_01",
            parent_question_id="Q_01",
            description="Positive alpha hypothesis",
            prior_probability=0.50,
        )

        metrics = {"dsr": 0.85, "p_value": 0.01, "sharpe_ratio": 2.1}
        updated = acc.update_hypothesis(h, metrics)

        assert updated.current_posterior > 0.50
        assert updated.bayes_factor_accumulated > 1.0

    def test_evidence_update_rejected(self) -> None:
        acc = BayesianEvidenceAccumulator(min_bayes_factor_prune=0.10)
        h = Hypothesis(
            hypothesis_id="HYP_01",
            parent_question_id="Q_01",
            description="Negative alpha hypothesis",
            prior_probability=0.50,
        )

        metrics = {"dsr": 0.10, "p_value": 0.90, "sharpe_ratio": -0.5}
        updated = acc.update_hypothesis(h, metrics)

        assert updated.current_posterior < 0.50
        assert updated.status == HypothesisStatus.REJECTED


class TestDuplicateExperimentDetector:
    """Test duplicate experiment detection."""

    def test_sha256_exact_duplicate(self, tmp_path: Path) -> None:
        from athena.catalog.models import ExperimentRecord
        from athena.catalog.registry import ExperimentRegistry

        registry = ExperimentRegistry(registry_file=tmp_path / "registry.json")
        catalog = ExperimentCatalog(registry=registry)
        detector = DuplicateExperimentDetector(catalog)

        cfg1 = {"symbol": "BTC/USD", "timeframe": "1h", "factor": 1.5}
        cand_hash = detector.compute_config_hash(cfg1)

        rec = ExperimentRecord(
            experiment_id="EXP_ORIGINAL",
            timestamp_utc="2026-08-03T00:00:00Z",
            symbol="BTC/USD",
            timeframe="1h",
            strategy_name="TestStrategy",
            strategy_params=cfg1,
            validation_method="wf",
            execution_time_seconds=1.0,
            git_commit_hash="head",
            dataset_sha256="hash",
            config_sha256=cand_hash,
            metrics={"sharpe_ratio": 1.5},
            tags=["test"],
        )
        registry.register(rec)

        is_dup, match_id, score = detector.check_duplicate(cfg1)
        assert is_dup is True
        assert match_id == "EXP_ORIGINAL"
        assert score == 1.0


class TestCampaignScheduler:
    """Test DAG scheduling and cascading pruning."""

    def test_dag_topological_sort_and_pruning(self) -> None:
        h1 = Hypothesis(
            hypothesis_id="HYP_ROOT",
            parent_question_id="Q_01",
            description="Root strategy",
            dependent_hypothesis_ids=["HYP_CHILD_1"],
        )
        h2 = Hypothesis(
            hypothesis_id="HYP_CHILD_1",
            parent_question_id="Q_01",
            description="Child parameter perturbation",
        )

        scheduler = CampaignScheduler([h1, h2])
        order = scheduler.get_topological_order()
        assert order == ["HYP_ROOT", "HYP_CHILD_1"]

        # Prune root
        pruned = scheduler.update_hypothesis_state("HYP_ROOT", HypothesisStatus.REJECTED)
        assert "HYP_CHILD_1" in pruned

        ready = scheduler.get_ready_trial_configs()
        assert len(ready) == 0


class TestCampaignEngineAndLedger:
    """Test campaign engine end-to-end execution and ledger audit trail."""

    def test_campaign_execution_flow(self, tmp_path: Path) -> None:
        q = ResearchQuestion(question_id="Q_01", text="Volatility alpha", target_asset_class="crypto")
        h1 = Hypothesis(
            hypothesis_id="HYP_01",
            parent_question_id="Q_01",
            description="VOL momentum",
            experiment_config_templates=[{"symbol": "BTC/USD", "timeframe": "1h"}],
        )

        cfg = CampaignConfig(
            campaign_id="CMP_E2E_01",
            name="E2E Research Campaign",
            questions=[q],
            hypotheses=[h1],
        )

        engine = CampaignEngine(storage_dir=str(tmp_path / "campaigns"))
        record = engine.initialize_campaign(cfg)
        assert record.state == CampaignState.INITIALIZED

        # Run campaign
        final_rec = engine.run_campaign("CMP_E2E_01")
        assert final_rec.state == CampaignState.COMPLETED
        assert len(final_rec.completed_trials) == 1

        # Check ledger file
        ledger = CampaignLedger("CMP_E2E_01", storage_dir=str(tmp_path / "campaigns"))
        events = ledger.read_all_events()
        assert len(events) >= 3

        # Check notebook generator output
        nb_gen = ResearchNotebookGenerator(final_rec, storage_dir=str(tmp_path / "campaigns"))
        summary_md = nb_gen.generate_markdown_summary()
        assert "Executive Research Campaign Report" in summary_md


class TestCampaignWorkspaceEndpoints:
    """Test FastAPI workspace endpoints for campaigns."""

    def test_campaigns_rest_endpoints(self, tmp_path: Path) -> None:
        app = create_workspace_app(root_dir=tmp_path)
        client = TestClient(app)

        engine = CampaignEngine(storage_dir=str(tmp_path / "artifacts/campaigns"))
        cfg = CampaignConfig(
            campaign_id="CMP_REST_01",
            name="REST Test Campaign",
            questions=[ResearchQuestion(question_id="Q_01", text="REST Question")],
            hypotheses=[Hypothesis(hypothesis_id="H_01", parent_question_id="Q_01", description="REST Hypo")],
        )
        engine.initialize_campaign(cfg)

        # GET /api/v1/campaigns
        res = client.get("/api/v1/campaigns")
        assert res.status_code == 200
        data = res.json()
        items = data["items"] if isinstance(data, dict) and "items" in data else data
        assert len(items) >= 1
        assert any(c["campaign_id"] == "CMP_REST_01" for c in items)

        # GET /api/v1/campaigns/CMP_REST_01
        res_detail = client.get("/api/v1/campaigns/CMP_REST_01")
        assert res_detail.status_code == 200
        assert res_detail.json()["name"] == "REST Test Campaign"

        # GET /api/v1/campaigns/CMP_REST_01/dag
        res_dag = client.get("/api/v1/campaigns/CMP_REST_01/dag")
        assert res_dag.status_code == 200
        assert len(res_dag.json()["nodes"]) == 1
