"""Unit tests for ATHENA Autonomous Research Director (ENG-20).

Test Coverage:
  - DirectorStateMachine: valid/invalid transition matrix & FSM errors
  - SystemMonitorEngine: cross-engine state audit
  - ResearchPrioritizer: EVR scoring and ranking
  - ComputeBudgeter: 0-1 Knapsack allocation optimization
  - DirectorScheduler: campaign registration, auto-pause, auto-resume
  - CompetingHypothesisManager: registration, conviction updates, dominance pruning
  - RoadmapGenerator: roadmap generation and Markdown export
  - HumanApprovalGate: approval request creation, approval, rejection, enforcement
  - AutonomousResearchDirector facade: end-to-end state machine cycle
  - Workspace REST routes: /api/v1/director/* endpoint coverage
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.director.allocation.budgeter import ComputeBudgeter
from athena.director.approval.human_gate import ApprovalGateError, HumanApprovalGate
from athena.director.competing.hypotheses_register import CompetingHypothesisManager
from athena.director.engine import AutonomousResearchDirector
from athena.director.fsm import DirectorState, DirectorStateMachine, StateMachineError
from athena.director.models import ComputeBudget, ResearchObjective
from athena.director.monitoring.engine import SystemMonitorEngine
from athena.director.prioritization.engine import ResearchPrioritizer
from athena.director.roadmap.generator import RoadmapGenerator
from athena.director.scheduler.director_scheduler import DirectorScheduler

# ── Fixtures ─────────────────────────────────────────────────────────────────


def _make_record(
    experiment_id: str,
    strategy_name: str = "MeanReversionStrategy",
    symbol: str = "BTCUSDT",
    timeframe: str = "1m",
    sharpe: float = 2.0,
    dsr: float = 0.97,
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
            "p_value": 0.02,
            "win_rate": 0.55,
            "max_drawdown": -0.10,
        },
        tags=["regime:trending"],
    )


@pytest.fixture()
def catalog_with_records(tmp_path: Path) -> ExperimentCatalog:
    reg_file = tmp_path / "registry.json"
    registry = ExperimentRegistry(registry_file=reg_file)
    r1 = _make_record("EXP_STRONG_001", sharpe=2.5, dsr=0.97)
    r2 = _make_record("EXP_WEAK_001", sharpe=-0.5, dsr=0.30)
    registry.register(r1)
    registry.register(r2)
    return ExperimentCatalog(registry=registry)


# ── DirectorStateMachine Tests ───────────────────────────────────────────────


class TestDirectorStateMachine:
    def test_valid_state_transitions(self) -> None:
        fsm = DirectorStateMachine()
        assert fsm.current_state == DirectorState.IDLE
        fsm.transition_to(DirectorState.MONITORING)
        assert fsm.current_state == DirectorState.MONITORING
        fsm.transition_to(DirectorState.EVALUATING_GAPS)
        assert fsm.current_state == DirectorState.EVALUATING_GAPS

    def test_invalid_state_transition_raises_error(self) -> None:
        fsm = DirectorStateMachine()
        with pytest.raises(StateMachineError):
            fsm.transition_to(DirectorState.DISPATCHING_CAMPAIGNS)


# ── SystemMonitorEngine Tests ────────────────────────────────────────────────


class TestSystemMonitorEngine:
    def test_audit_system_health(self, catalog_with_records: ExperimentCatalog) -> None:
        monitor = SystemMonitorEngine(catalog=catalog_with_records)
        health = monitor.audit_system_health()
        assert health["total_experiment_records"] == 2
        assert health["unique_strategies_tested"] == 1
        assert health["degraded_records_count"] == 0


# ── ResearchPrioritizer Tests ────────────────────────────────────────────────


class TestResearchPrioritizer:
    def test_prioritize_and_rank_objectives(self, catalog_with_records: ExperimentCatalog) -> None:
        prioritizer = ResearchPrioritizer(catalog=catalog_with_records)
        obj1 = prioritizer.prioritize_objective(
            objective_id="OBJ_01",
            title="Optimize Window",
            target_strategy="MeanReversionStrategy",
            target_symbol="BTCUSDT",
            target_timeframe="1m",
            parameter_options=[10, 20, 30, 40],
        )
        obj2 = prioritizer.prioritize_objective(
            objective_id="OBJ_02",
            title="Explore TrendFollowing",
            target_strategy="TrendFollowingStrategy",
            target_symbol="ETHUSDT",
            target_timeframe="5m",
            parameter_options=[50, 100, 150, 200, 250, 300, 350, 400],
            is_new_regime=True,
        )
        ranked = prioritizer.rank_objectives([obj1, obj2])
        assert len(ranked) == 2
        assert ranked[0].evr_score >= ranked[1].evr_score


# ── ComputeBudgeter Tests ────────────────────────────────────────────────────


class TestComputeBudgeter:
    def test_allocate_budget_knapsack(self) -> None:
        budgeter = ComputeBudgeter()
        budget = ComputeBudget(max_trials=10, max_execution_seconds=3600.0)

        objs = [
            ResearchObjective(
                objective_id="OBJ_1",
                title="High Utility",
                target_strategy="S1",
                target_symbol="BTC",
                target_timeframe="1m",
                evr_score=2.5,
                information_gain_bits=1.5,
                confidence_gap=0.5,
                estimated_cost_trials=4,
            ),
            ResearchObjective(
                objective_id="OBJ_2",
                title="Medium Utility",
                target_strategy="S2",
                target_symbol="ETH",
                target_timeframe="5m",
                evr_score=1.8,
                information_gain_bits=1.0,
                confidence_gap=0.4,
                estimated_cost_trials=5,
            ),
        ]

        updated_budget, allocated = budgeter.allocate_budget(budget, objs)
        assert len(allocated) == 2
        assert updated_budget.allocated_trials == 9


# ── DirectorScheduler Tests ──────────────────────────────────────────────────


class TestDirectorScheduler:
    def test_campaign_pause_and_resume(self, catalog_with_records: ExperimentCatalog) -> None:
        scheduler = DirectorScheduler(catalog=catalog_with_records)
        scheduler.register_campaign("CMP_01", {"name": "Test Campaign"})

        assert "CMP_01" in scheduler.active_campaigns
        scheduler.pause_campaign("CMP_01", reason="Manual test pause")
        assert "CMP_01" not in scheduler.active_campaigns
        assert "CMP_01" in scheduler.paused_campaigns

        scheduler.resume_campaign("CMP_01")
        assert "CMP_01" in scheduler.active_campaigns


# ── CompetingHypothesisManager Tests ─────────────────────────────────────────


class TestCompetingHypothesisManager:
    def test_hypothesis_registration_and_pruning(self, catalog_with_records: ExperimentCatalog) -> None:
        mgr = CompetingHypothesisManager(catalog=catalog_with_records)
        hypo = mgr.register_hypothesis(
            hypothesis_id="HYP_COMPETE_01",
            strategy_name="MeanReversionStrategy",
            regime="high_volatility",
        )
        assert hypo["status"] == "ACTIVE"

        updated = mgr.update_hypothesis_conviction("HYP_COMPETE_01", 0.05)
        assert updated is not None
        assert updated["status"] == "DOMINATED_PRUNED"


# ── RoadmapGenerator Tests ───────────────────────────────────────────────────


class TestRoadmapGenerator:
    def test_generate_and_export_markdown(self) -> None:
        generator = RoadmapGenerator()
        budget = ComputeBudget(max_trials=20)
        obj = ResearchObjective(
            objective_id="OBJ_ROADMAP_01",
            title="Roadmap Test Objective",
            target_strategy="MeanReversionStrategy",
            target_symbol="BTCUSDT",
            target_timeframe="1m",
            evr_score=1.5,
            information_gain_bits=1.0,
            confidence_gap=0.5,
            estimated_cost_trials=5,
            status="APPROVED",
        )
        roadmap = generator.generate_roadmap(
            budget=budget,
            objectives=[obj],
            competing_summary=[],
            active_campaign_ids=["CMP_01"],
            paused_campaign_ids=[],
        )

        markdown = generator.export_markdown(roadmap)
        assert "ATHENA Weekly Quantitative Research Roadmap" in markdown
        assert "OBJ_ROADMAP_01" in markdown


# ── HumanApprovalGate Tests ──────────────────────────────────────────────────


class TestHumanApprovalGate:
    def test_approval_request_lifecycle(self) -> None:
        gate = HumanApprovalGate()
        token = gate.create_approval_request("OBJ_TEST", "Test Title", {"param": 10})
        assert token is not None
        assert len(gate.list_pending()) == 1

        # Strict enforcement before approval raises ApprovalGateError
        with pytest.raises(ApprovalGateError):
            gate.enforce_approval(token)

        assert gate.approve(token) is True
        assert gate.is_approved(token) is True
        # Enforcement succeeds post-approval
        gate.enforce_approval(token)


# ── AutonomousResearchDirector Facade Tests ─────────────────────────────────


class TestAutonomousResearchDirectorFacade:
    def test_run_lifecycle_cycle_end_to_end(self, catalog_with_records: ExperimentCatalog) -> None:
        director = AutonomousResearchDirector(catalog=catalog_with_records)
        specs = [
            {
                "objective_id": "OBJ_FACADE_01",
                "title": "Facade Test",
                "target_strategy": "MeanReversionStrategy",
                "target_symbol": "BTCUSDT",
                "target_timeframe": "1m",
                "parameter_options": [10, 20],
            }
        ]
        status = director.run_lifecycle_cycle(candidate_objective_specs=specs)
        assert status.current_state == DirectorState.AWAITING_HUMAN_APPROVAL.value
        assert status.pending_approvals_count == 1

        roadmap = director.get_roadmap()
        assert roadmap is not None
        assert len(roadmap.prioritized_objectives) == 1

        # Perform human sign-off
        pending = director.approval_gate.list_pending()
        token = pending[0]["token"]
        assert director.approve_token(token) is True
        assert director.fsm.current_state == DirectorState.IDLE


# ── Workspace REST Route Tests ───────────────────────────────────────────────


class TestDirectorWorkspaceRoutes:
    @pytest.fixture()
    def client(self, tmp_path: Path, catalog_with_records: ExperimentCatalog) -> TestClient:
        from athena.workspace.server.app import create_workspace_app
        from athena.workspace.server.dependencies import reset_workspace_context

        reset_workspace_context()

        reg_file = tmp_path / "artifacts" / "catalog" / "registry.json"
        reg_file.parent.mkdir(parents=True, exist_ok=True)
        catalog_with_records.registry.save()

        app = create_workspace_app(root_dir=tmp_path)
        return TestClient(app)

    def test_status_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/director/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "current_state" in data

    def test_monitor_endpoint(self, client: TestClient) -> None:
        resp = client.post("/api/v1/director/monitor")
        assert resp.status_code == 200
        data = resp.json()
        assert data["current_state"] == "AWAITING_HUMAN_APPROVAL"

    def test_roadmap_endpoint(self, client: TestClient) -> None:
        client.post("/api/v1/director/monitor")
        resp = client.get("/api/v1/director/roadmap")
        assert resp.status_code == 200
        data = resp.json()
        assert "roadmap_id" in data

    def test_approve_endpoint(self, client: TestClient) -> None:
        client.post("/api/v1/director/monitor")
        # Direct approval post
        token_resp = client.post("/api/v1/director/approve", json={"token": "INVALID_TOKEN"})
        assert token_resp.status_code == 400
