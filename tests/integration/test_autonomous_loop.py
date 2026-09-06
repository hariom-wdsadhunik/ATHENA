r"""Focused Regression Test Suite for ATHENA Autonomous Research Loop (Sprint 2 Task 3 Regression Audit).

Tests:
  1. valid proposal creates correct dataset_id (DS_\d{6})
  2. symbol is never substituted for dataset_id
  3. missing Sharpe remains zero/unknown (no 1.5 default)
  4. missing DSR remains zero/unknown (no 0.85 default)
  5. campaign does not finish early (multi-experiment campaign)
  6. duplicate completion callback is harmless (idempotent)
  7. duplicate approval does not create two campaigns (single-use token)
  8. invalid approval token cannot dispatch
  9. failed job correctly updates campaign
 10. concurrent campaign does not incorrectly reset Director to IDLE
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.registry import ExperimentRegistry
from athena.director.approval.human_gate import ApprovalGateError, HumanApprovalGate
from athena.director.bridge.campaign_dispatcher import (
    CampaignDispatcherBridge,
    DispatcherBridgeError,
)
from athena.director.bridge.completion_callback import ResearchCompletionCallbackHandler
from athena.director.engine import AutonomousResearchDirector
from athena.director.fsm import DirectorState
from athena.models.campaign import CampaignStatus
from athena.models.research_job import ResearchJobStatus
from athena.research.execution import ResearchExecutionEngine


def test_valid_proposal_creates_correct_dataset_id() -> None:
    """Verify ProposalConverter and Dispatcher format correct dataset contracts."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)
        gate = HumanApprovalGate()

        # Register a mock dataset metadata in registry
        from athena.datasets.models import DatasetMetadata, DatasetValidationResult
        ds_meta = DatasetMetadata(
            dataset_id="DS_000001",
            dataset_name="EURUSD_1H_DS_000001",
            asset_class="forex",
            symbol="EURUSD",
            timeframe="1h",
            source_file="raw/EURUSD.csv",
            parquet_file="parquet/DS_000001.parquet",
            sha256="a" * 64,
            rows=1000,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
            start_timestamp="2026-01-01T00:00:00Z",
            end_timestamp="2026-01-02T00:00:00Z",
            imported_at="2026-01-02T00:00:00Z",
            validation_score=100.0,
        )
        ds_val = DatasetValidationResult(duplicate_rows=0, missing_rows=0, invalid_ohlc=0, unordered_rows=0, missing_values=0, health_score=100.0)
        engine.dataset_service.registry.register_dataset(ds_meta, ds_val)

        token = gate.create_approval_request("OBJ_01", "EURUSD Research", {"symbol": "EURUSD", "strategy": "MeanReversionStrategy"})
        gate.approve(token)

        dispatcher = CampaignDispatcherBridge(engine, gate)
        camp = dispatcher.dispatch_approved_token(token)

        assert camp.dataset_id == "DS_000001"
        assert camp.dataset_id != "EURUSD"


def test_symbol_is_never_substituted_for_dataset_id() -> None:
    """Verify symbol is not substituted as dataset_id if dataset is un-registered."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)
        gate = HumanApprovalGate()

        token = gate.create_approval_request("OBJ_UNKNOWN", "UNKNOWN Symbol Test", {"symbol": "UNKNOWN_SYM", "strategy": "MeanReversionStrategy"})
        gate.approve(token)

        dispatcher = CampaignDispatcherBridge(engine, gate)
        with pytest.raises(DispatcherBridgeError, match="No registered dataset found"):
            dispatcher.dispatch_approved_token(token)


def test_missing_sharpe_remains_zero() -> None:
    """Verify missing Sharpe ratio remains None (Unavailable), not fake positive 1.5."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        camp = engine.create_campaign({"name": "Test Camp", "total_experiments": 10})
        job = engine.submit_job({"campaign_id": camp.campaign_id, "question": "Q"})

        # Job progress with no latest_result (empty)
        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job.job_id)

        updated_camp = engine.get_campaign(camp.campaign_id)
        assert updated_camp is not None
        assert updated_camp.average_sharpe is None
        assert updated_camp.average_sharpe != 1.5


def test_missing_dsr_remains_zero() -> None:
    """Verify missing DSR remains None (Unavailable), not fake positive 0.85."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        camp = engine.create_campaign({"name": "Test Camp", "total_experiments": 10})
        job = engine.submit_job({"campaign_id": camp.campaign_id, "question": "Q"})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job.job_id)

        updated_camp = engine.get_campaign(camp.campaign_id)
        assert updated_camp is not None
        assert updated_camp.average_dsr is None
        assert updated_camp.average_dsr != 0.85


def test_campaign_does_not_finish_early() -> None:
    """Verify multi-experiment campaign stays RUNNING when completed < total_experiments."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        camp = engine.create_campaign({"name": "Multi-exp Campaign", "total_experiments": 10})
        job = engine.submit_job({"campaign_id": camp.campaign_id, "question": "Q"})

        # Update job progress to 2 completed out of 10
        from athena.models.research_job import ResearchJobProgress
        prog = ResearchJobProgress(current_stage="RUNNING", completed_experiments=2, total_experiments=10)
        with engine._lock:
            engine._jobs[job.job_id] = job.model_copy(update={"status": ResearchJobStatus.RUNNING, "progress": prog})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job.job_id)

        updated_camp = engine.get_campaign(camp.campaign_id)
        assert updated_camp is not None
        assert updated_camp.completed_experiments == 2
        assert updated_camp.status == CampaignStatus.RUNNING
        assert updated_camp.status != CampaignStatus.COMPLETED


def test_duplicate_completion_callback_is_harmless() -> None:
    """Verify calling handle_job_completion twice is idempotent."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        camp = engine.create_campaign({"name": "Idempotent Camp", "total_experiments": 1})
        job = engine.submit_job({"campaign_id": camp.campaign_id, "question": "Q"})

        from athena.models.research_job import ResearchJobProgress
        res = {"experiment_id": "EXP_01", "sharpe_ratio": 2.1, "dsr_score": 1.1}
        prog = ResearchJobProgress(current_stage="COMPLETE", completed_experiments=1, total_experiments=1, latest_result=res)
        with engine._lock:
            engine._jobs[job.job_id] = job.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job.job_id)
        handler.handle_job_completion(job.job_id)

        updated_camp = engine.get_campaign(camp.campaign_id)
        assert updated_camp is not None
        assert updated_camp.completed_experiments == 1
        assert updated_camp.status == CampaignStatus.COMPLETED


def test_duplicate_approval_does_not_create_two_campaigns() -> None:
    """Verify an approval token cannot be re-approved or dispatched twice."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)
        gate = HumanApprovalGate()

        # Register dataset so dispatcher can resolve ID
        from athena.datasets.models import DatasetMetadata, DatasetValidationResult
        ds_val = DatasetValidationResult(
            duplicate_rows=0, missing_rows=0, invalid_ohlc=0, unordered_rows=0, missing_values=0, health_score=100.0
        )
        engine.dataset_service.registry.register_dataset(DatasetMetadata(
            dataset_id="DS_000001", dataset_name="N", asset_class="forex", symbol="XAUUSD", timeframe="1h",
            source_file="f", parquet_file="p", sha256="a"*64, rows=1, columns=[], start_timestamp="s", end_timestamp="e", imported_at="i", validation_score=100.0
        ), ds_val)

        token = gate.create_approval_request("OBJ_DUP", "Dup Test", {"symbol": "XAUUSD", "strategy": "S"})
        assert gate.approve(token) is True
        assert gate.approve(token) is False  # Re-approval rejected

        dispatcher = CampaignDispatcherBridge(engine, gate)
        camp1 = dispatcher.dispatch_approved_token(token)
        assert camp1 is not None

        with pytest.raises(DispatcherBridgeError, match="already been dispatched"):
            dispatcher.dispatch_approved_token(token)

        assert len(engine.list_campaigns()) == 1


def test_invalid_approval_token_cannot_dispatch() -> None:
    """Verify an invalid or unapproved token raises error during dispatch."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)
        gate = HumanApprovalGate()

        dispatcher = CampaignDispatcherBridge(engine, gate)
        with pytest.raises(ApprovalGateError):
            dispatcher.dispatch_approved_token("INVALID_TOKEN_999")


def test_failed_job_correctly_updates_campaign() -> None:
    """Verify a FAILED research job correctly updates campaign metrics and status."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        camp = engine.create_campaign({"name": "Fail Test Camp", "total_experiments": 1})
        job = engine.submit_job({"campaign_id": camp.campaign_id, "question": "Q"})

        with engine._lock:
            engine._jobs[job.job_id] = job.model_copy(update={"status": ResearchJobStatus.FAILED})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job.job_id)

        updated_camp = engine.get_campaign(camp.campaign_id)
        assert updated_camp is not None
        assert updated_camp.failed_experiments == 1
        assert updated_camp.status == CampaignStatus.FAILED


def test_concurrent_campaign_does_not_reset_director_to_idle() -> None:
    """Verify Director FSM stays in SUPERVISING_EXECUTION if another campaign is RUNNING."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)
        catalog_registry = ExperimentRegistry(tmp_path / "registry.json")
        catalog = ExperimentCatalog(catalog_registry)

        director = AutonomousResearchDirector(catalog=catalog, execution_engine=engine)
        engine.director = director
        director.fsm.transition_to(DirectorState.MONITORING)
        director.fsm.transition_to(DirectorState.EVALUATING_GAPS)
        director.fsm.transition_to(DirectorState.ALLOCATING_COMPUTE)
        director.fsm.transition_to(DirectorState.PLANNING_ROADMAP)
        director.fsm.transition_to(DirectorState.AWAITING_HUMAN_APPROVAL)
        director.fsm.transition_to(DirectorState.DISPATCHING_CAMPAIGNS)
        director.fsm.transition_to(DirectorState.SUPERVISING_EXECUTION)

        # Create 2 running campaigns
        engine.create_campaign({"campaign_id": "CMP_0001", "name": "C1", "total_experiments": 1})
        engine.create_campaign({"campaign_id": "CMP_0002", "name": "C2", "total_experiments": 10})
        engine.start_campaign("CMP_0001", submit_jobs=False)
        engine.start_campaign("CMP_0002", submit_jobs=False)

        job1 = engine.submit_job({"campaign_id": "CMP_0001", "question": "Q1"})

        # Complete job 1 (CMP_0001 finishes, but CMP_0002 is still RUNNING)
        from athena.models.research_job import ResearchJobProgress
        prog = ResearchJobProgress(current_stage="COMPLETE", completed_experiments=1, total_experiments=1)
        with engine._lock:
            engine._jobs[job1.job_id] = job1.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog})

        handler = ResearchCompletionCallbackHandler(engine, director=director)
        handler.handle_job_completion(job1.job_id)

        # Director must remain in SUPERVISING_EXECUTION because CMP_0002 is still RUNNING
        assert director.fsm.current_state == DirectorState.SUPERVISING_EXECUTION


def test_calculated_zero_vs_missing_sharpe_and_dsr_semantics() -> None:
    """Verify calculated 0.0 metrics are preserved as floats while missing metrics remain None."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        # TEST 1 & 3: Calculated Sharpe = 0.0 and DSR = 0.0 remain float 0.0
        engine.create_campaign({"campaign_id": "CMP_ZERO", "name": "Zero Test", "total_experiments": 1})
        engine.start_campaign("CMP_ZERO", submit_jobs=False)
        job1 = engine.submit_job({"campaign_id": "CMP_ZERO", "question": "Q Zero"})

        from athena.models.research_job import ResearchJobProgress, ResearchJobStatus
        prog1 = ResearchJobProgress(
            current_stage="COMPLETE",
            completed_experiments=1,
            total_experiments=1,
            latest_result={"experiment_id": "EXP_ZERO", "sharpe_ratio": 0.0, "dsr_score": 0.0},
        )
        with engine._lock:
            engine._jobs[job1.job_id] = job1.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog1})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job1.job_id)

        c1 = engine.get_campaign("CMP_ZERO")
        assert c1 is not None
        assert c1.average_sharpe == 0.0
        assert c1.average_dsr == 0.0
        assert c1.best_sharpe == 0.0
        assert c1.best_experiment_id == "EXP_ZERO"

        # TEST 2 & 4 & 6: Missing Sharpe & DSR remain None (Unavailable) and do not manufacture 0.0
        engine.create_campaign({"campaign_id": "CMP_NONE", "name": "None Test", "total_experiments": 1})
        engine.start_campaign("CMP_NONE", submit_jobs=False)
        job2 = engine.submit_job({"campaign_id": "CMP_NONE", "question": "Q None"})

        prog2 = ResearchJobProgress(
            current_stage="COMPLETE",
            completed_experiments=1,
            total_experiments=1,
            latest_result={"experiment_id": "EXP_NONE", "sharpe_ratio": None, "dsr_score": None},
        )
        with engine._lock:
            engine._jobs[job2.job_id] = job2.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog2})

        handler.handle_job_completion(job2.job_id)

        c2 = engine.get_campaign("CMP_NONE")
        assert c2 is not None
        assert c2.average_sharpe is None
        assert c2.average_dsr is None
        assert c2.best_sharpe is None


def test_campaign_aggregation_ignores_unavailable_metrics() -> None:
    """TEST 5: Verify campaign aggregation ignores unavailable metrics when valid calculated metrics exist."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = ResearchExecutionEngine(root_dir=tmp_path)

        engine.create_campaign({"campaign_id": "CMP_MIXED", "name": "Mixed Test", "total_experiments": 2})
        engine.start_campaign("CMP_MIXED", submit_jobs=False)
        job1 = engine.submit_job({"campaign_id": "CMP_MIXED", "question": "Q1"})
        job2 = engine.submit_job({"campaign_id": "CMP_MIXED", "question": "Q2"})

        from athena.models.research_job import ResearchJobProgress, ResearchJobStatus
        # Job 1 has valid calculated Sharpe = 1.5, DSR = 0.90
        prog1 = ResearchJobProgress(
            current_stage="COMPLETE",
            completed_experiments=1,
            total_experiments=2,
            latest_result={"experiment_id": "EXP_01", "sharpe_ratio": 1.5, "dsr_score": 0.90},
        )
        with engine._lock:
            engine._jobs[job1.job_id] = job1.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog1})

        handler = ResearchCompletionCallbackHandler(engine)
        handler.handle_job_completion(job1.job_id)

        # Job 2 failed / has unavailable metric (None)
        prog2 = ResearchJobProgress(
            current_stage="COMPLETE",
            completed_experiments=2,
            total_experiments=2,
            latest_result={"experiment_id": "EXP_02", "sharpe_ratio": None, "dsr_score": None},
        )
        with engine._lock:
            engine._jobs[job2.job_id] = job2.model_copy(update={"status": ResearchJobStatus.COMPLETE, "progress": prog2})

        handler.handle_job_completion(job2.job_id)

        c = engine.get_campaign("CMP_MIXED")
        assert c is not None
        assert c.average_sharpe == 1.5
        assert c.best_sharpe == 1.5
        assert c.best_experiment_id == "EXP_01"


def test_scientist_and_knowledge_do_not_treat_unavailable_metrics_as_evidence() -> None:
    """TEST 7: Verify Scientist and Knowledge layers handle records with missing metrics."""
    from athena.catalog.catalog import ExperimentCatalog
    from athena.catalog.models import ExperimentRecord
    from athena.catalog.registry import ExperimentRegistry
    from athena.scientist.evidence.retriever import EvidenceRetriever

    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        registry = ExperimentRegistry(tmp_path / "registry.json")
        catalog = ExperimentCatalog(registry)

        rec = ExperimentRecord(
            experiment_id="EXP_UNAVAIL",
            timestamp_utc="2026-01-01T00:00:00Z",
            symbol="EURUSD",
            timeframe="1h",
            strategy_name="TestStrat",
            validation_method="Walk Forward",
            execution_time_seconds=1.0,
            git_commit_hash="abc",
            dataset_sha256="def",
            config_sha256="ghi",
            metrics={},  # No metrics calculated
        )
        registry.register(rec)

        retriever = EvidenceRetriever(catalog)
        citation = retriever.get_citation_for_experiment("EXP_UNAVAIL")
        assert citation.metrics_snapshot == {}
        assert "Sharpe=UNAVAILABLE" in citation.description
        assert "EXP_UNAVAIL" in citation.description

