"""Integration test suite for ATHENA v3 Autonomous Research Loop Closure (Sprint 2 Task 3 Phase 2I).

Verifies end-to-end loop:
Scientist proposals -> Director FSM -> Human Approval Gate -> Campaign Dispatcher ->
Execution Engine -> Completion Callback -> Campaign Metrics -> Knowledge Ingestion -> Director Cycle Reset.
"""

import time
from pathlib import Path
from tempfile import TemporaryDirectory

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.registry import ExperimentRegistry
from athena.director.engine import AutonomousResearchDirector
from athena.director.fsm import DirectorState
from athena.director.recovery.rehydration_supervisor import RehydrationSupervisor
from athena.knowledge.engine import KnowledgeEngine
from athena.models.campaign import CampaignStatus
from athena.research.execution import ResearchExecutionEngine
from athena.scientist.adapter.proposal_converter import ProposalConverter
from athena.scientist.models import ExperimentProposal


def test_proposal_converter_adapter() -> None:
    """Test ProposalConverter transforms Scientist proposal into Director objective."""
    proposal = ExperimentProposal(
        proposal_id="PROP_0001",
        title="Test Mean Reversion Alpha",
        rationale="High EVOI based on historical regime evidence",
        suggested_config={"strategy_name": "MeanReversionStrategy", "symbol": "EURUSD", "total_experiments": 5},
        expected_information_gain=1.85,
        composite_utility_score=0.92,
    )
    spec = ProposalConverter.proposal_to_spec(proposal)
    assert spec["objective_id"] == "PROP_0001"
    assert spec["target_strategy"] == "MeanReversionStrategy"
    assert spec["target_symbol"] == "EURUSD"

    obj = ProposalConverter.proposal_to_objective(proposal)
    assert obj.objective_id == "PROP_0001"
    assert obj.target_strategy == "MeanReversionStrategy"
    assert obj.information_gain_bits == 1.85


def test_end_to_end_autonomous_research_loop() -> None:
    """Test complete autonomous loop cycle from Director planning to Campaign completion."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        catalog_registry = ExperimentRegistry(tmp_path / "registry.json")
        catalog = ExperimentCatalog(catalog_registry)
        knowledge_engine = KnowledgeEngine(catalog)

        execution_engine = ResearchExecutionEngine(root_dir=tmp_path)
        director = AutonomousResearchDirector(
            catalog=catalog,
            knowledge_engine=knowledge_engine,
            execution_engine=execution_engine,
        )
        execution_engine.director = director

        # 1. Run Director lifecycle cycle (triggers Scientist auto-proposal polling)
        record = director.run_lifecycle_cycle()
        assert record.current_state == DirectorState.AWAITING_HUMAN_APPROVAL.value
        assert record.pending_approvals_count > 0

        pending_list = director.approval_gate.list_pending()
        token = pending_list[0]["token"]

        # 2. Approve token -> Campaign Dispatcher creates and starts Campaign
        approved = director.approve_token(token)
        assert approved is True

        campaigns = execution_engine.list_campaigns()
        assert len(campaigns) == 1
        camp = campaigns[0]
        assert camp.status in (CampaignStatus.RUNNING, CampaignStatus.COMPLETED)

        # 3. Wait for background execution thread completion (sub-second execution)
        max_wait = 5.0
        start_wait = time.time()
        while time.time() - start_wait < max_wait:
            c = execution_engine.get_campaign(camp.campaign_id)
            if c and c.status == CampaignStatus.COMPLETED:
                break
            time.sleep(0.1)

        final_camp = execution_engine.get_campaign(camp.campaign_id)
        assert final_camp is not None
        assert final_camp.status == CampaignStatus.COMPLETED
        assert final_camp.completed_experiments > 0
        assert final_camp.average_sharpe > 0.0


def test_rehydration_supervisor(tmp_path: Path) -> None:
    """Test RehydrationSupervisor saves and loads Director state."""
    supervisor = RehydrationSupervisor(storage_dir=tmp_path)
    supervisor.save_state(
        fsm_state="AWAITING_HUMAN_APPROVAL",
        pending_approvals=[{"token": "TOK_123", "objective_id": "OBJ_1"}],
    )

    loaded = supervisor.load_state()
    assert loaded is not None
    assert loaded["fsm_state"] == "AWAITING_HUMAN_APPROVAL"
    assert loaded["pending_approvals"][0]["token"] == "TOK_123"
