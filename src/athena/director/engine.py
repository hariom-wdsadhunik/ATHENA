"""Autonomous Research Director master facade for ATHENA v2 (ENG-20).

Master supervisor governing the complete quantitative research lifecycle.
Level 10 / 10.5 architecture facade.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.director.allocation.budgeter import ComputeBudgeter
from athena.director.approval.human_gate import HumanApprovalGate
from athena.director.competing.hypotheses_register import CompetingHypothesisManager
from athena.director.fsm import DirectorState, DirectorStateMachine
from athena.director.models import (
    ComputeBudget,
    DirectorStateRecord,
    ResearchObjective,
    ResearchRoadmap,
)
from athena.director.monitoring.engine import SystemMonitorEngine
from athena.director.prioritization.engine import ResearchPrioritizer
from athena.director.roadmap.generator import RoadmapGenerator
from athena.director.scheduler.director_scheduler import DirectorScheduler
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.reasoning.engine import ResearchReasoningEngine


class AutonomousResearchDirector:
    """Level 10 / 10.5 Autonomous Research Director facade."""

    def __init__(
        self,
        catalog: ExperimentCatalog,
        knowledge_engine: KnowledgeEngine | None = None,
        scientist_engine: ResearchReasoningEngine | None = None,
        budget: ComputeBudget | None = None,
        execution_engine: Any | None = None,
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine
        self.scientist_engine = scientist_engine
        self.budget = budget or ComputeBudget()
        self.execution_engine = execution_engine

        self.fsm = DirectorStateMachine()
        self.monitor = SystemMonitorEngine(
            catalog=catalog,
            knowledge_engine=knowledge_engine,
            scientist_engine=scientist_engine,
        )
        self.prioritizer = ResearchPrioritizer(catalog=catalog)
        self.budgeter = ComputeBudgeter()
        self.scheduler = DirectorScheduler(catalog=catalog)
        self.hypo_manager = CompetingHypothesisManager(catalog=catalog)
        self.roadmap_generator = RoadmapGenerator()
        self.approval_gate = HumanApprovalGate()

        self._last_roadmap: ResearchRoadmap | None = None

    def run_lifecycle_cycle(
        self, candidate_objective_specs: list[dict[str, Any]] | None = None
    ) -> DirectorStateRecord:
        """Run a complete Director state machine cycle."""
        if self.fsm.current_state != DirectorState.IDLE:
            self.fsm.reset()

        # 1. IDLE -> MONITORING
        self.fsm.transition_to(DirectorState.MONITORING)
        self.monitor.audit_system_health()

        # 2. MONITORING -> EVALUATING_GAPS
        self.fsm.transition_to(DirectorState.EVALUATING_GAPS)
        candidates: list[ResearchObjective] = []

        if not candidate_objective_specs:
            from athena.scientist.adapter.proposal_converter import ProposalConverter
            from athena.scientist.reasoning.recommender import ScientistRecommender

            recommender = ScientistRecommender(
                catalog=self.catalog, knowledge_engine=self.knowledge_engine
            )
            proposals = recommender.recommend_proposals(limit=3)
            candidate_objective_specs = ProposalConverter.proposals_to_specs(proposals)

        if candidate_objective_specs:
            for spec in candidate_objective_specs:
                obj = self.prioritizer.prioritize_objective(
                    objective_id=spec["objective_id"],
                    title=spec["title"],
                    target_strategy=spec["target_strategy"],
                    target_symbol=spec["target_symbol"],
                    target_timeframe=spec["target_timeframe"],
                    parameter_options=spec.get("parameter_options", [10, 20]),
                )
                candidates.append(obj)

        ranked = self.prioritizer.rank_objectives(candidates)

        # 3. EVALUATING_GAPS -> ALLOCATING_COMPUTE
        self.fsm.transition_to(DirectorState.ALLOCATING_COMPUTE)
        updated_budget, allocated_objs = self.budgeter.allocate_budget(self.budget, ranked)
        self.budget = updated_budget

        # 4. ALLOCATING_COMPUTE -> PLANNING_ROADMAP
        self.fsm.transition_to(DirectorState.PLANNING_ROADMAP)
        roadmap = self.roadmap_generator.generate_roadmap(
            budget=self.budget,
            objectives=allocated_objs,
            competing_summary=self.hypo_manager.get_competing_summary(),
            active_campaign_ids=list(self.scheduler.active_campaigns.keys()),
            paused_campaign_ids=list(self.scheduler.paused_campaigns.keys()),
        )
        self._last_roadmap = roadmap

        # 5. Create human approval requests for allocated objectives
        for obj in allocated_objs:
            self.approval_gate.create_approval_request(
                objective_id=obj.objective_id,
                title=obj.title,
                details={"strategy": obj.target_strategy, "symbol": obj.target_symbol},
            )

        # 6. PLANNING_ROADMAP -> AWAITING_HUMAN_APPROVAL
        self.fsm.transition_to(DirectorState.AWAITING_HUMAN_APPROVAL)

        return self.get_status_record()

    def get_status_record(self) -> DirectorStateRecord:
        """Return current DirectorStateRecord."""
        pending = self.approval_gate.list_pending()
        budget_percent = (
            (self.budget.allocated_trials / self.budget.max_trials) * 100.0
            if self.budget.max_trials > 0
            else 0.0
        )

        return DirectorStateRecord(
            current_state=self.fsm.current_state.value,
            active_objectives_count=len(self._last_roadmap.prioritized_objectives)
            if self._last_roadmap
            else 0,
            active_campaigns_count=len(self.scheduler.active_campaigns),
            paused_campaigns_count=len(self.scheduler.paused_campaigns),
            budget_usage_percent=round(budget_percent, 2),
            last_roadmap_id=self._last_roadmap.roadmap_id if self._last_roadmap else None,
            pending_approvals_count=len(pending),
        )

    def get_roadmap(self) -> ResearchRoadmap | None:
        """Return active research roadmap."""
        return self._last_roadmap

    def approve_token(self, token: str) -> bool:
        """Approve a pending human sign-off request and dispatch campaign if engine available."""
        success = self.approval_gate.approve(token)
        if success:
            if self.execution_engine is not None:
                from athena.director.bridge.campaign_dispatcher import CampaignDispatcherBridge

                dispatcher = CampaignDispatcherBridge(
                    execution_engine=self.execution_engine,
                    approval_gate=self.approval_gate,
                )
                dispatcher.dispatch_approved_token(token)

            if (
                self.fsm.current_state == DirectorState.AWAITING_HUMAN_APPROVAL
                and not self.approval_gate.list_pending()
            ):
                self.fsm.transition_to(DirectorState.DISPATCHING_CAMPAIGNS)
                self.fsm.transition_to(DirectorState.SUPERVISING_EXECUTION)
                if self.execution_engine is None:
                    self.fsm.transition_to(DirectorState.AUDITING_PAUSED)
                    self.fsm.transition_to(DirectorState.IDLE)
        return success

    def dispatch_approved_proposal(
        self,
        proposal_id_or_request_id: str,
        proposal: Any | None = None,
    ) -> Any:
        """Dispatch an approved ValidatedResearchProposal to a research campaign.

        Args:
            proposal_id_or_request_id: Proposal identifier (PROP_...) or approval request identifier (REQ_...).
            proposal: Optional explicit ValidatedResearchProposal instance to verify against approved snapshot.

        Returns:
            Dispatched Campaign instance.

        Raises:
            ApprovalGateError: If execution engine is not configured on Director.
            DispatcherBridgeError: If proposal is not found, not approved, mutated, or invalid.
        """
        if self.execution_engine is None:
            from athena.director.approval.human_gate import ApprovalGateError

            raise ApprovalGateError("Execution engine not configured on AutonomousResearchDirector.")

        from athena.director.bridge.campaign_dispatcher import CampaignDispatcherBridge

        dispatcher = CampaignDispatcherBridge(
            execution_engine=self.execution_engine,
            approval_gate=self.approval_gate,
        )
        camp = dispatcher.dispatch_approved_proposal(proposal_id_or_request_id, proposal=proposal)

        if (
            self.fsm.current_state == DirectorState.AWAITING_HUMAN_APPROVAL
            and not self.approval_gate.list_pending_proposals()
        ):
            self.fsm.transition_to(DirectorState.DISPATCHING_CAMPAIGNS)
            self.fsm.transition_to(DirectorState.SUPERVISING_EXECUTION)

        return camp

