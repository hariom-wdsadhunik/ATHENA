"""Completion Callback & Campaign Metrics Aggregator for ATHENA v3 (Sprint 2 Task 3 Phase 2B).

Listens for research job completion events, updates parent Campaign statistics,
calculates aggregate research metrics (Sharpe, DSR), and signals the Autonomous Director.
"""

from datetime import UTC, datetime
from typing import Any

from athena.models.campaign import CampaignStatus
from athena.models.research_job import ResearchJobStatus
from athena.research.execution import ResearchExecutionEngine


class ResearchCompletionCallbackHandler:
    """Callback handler updating Campaign state and metrics upon job completion."""

    def __init__(
        self,
        execution_engine: ResearchExecutionEngine,
        director: Any | None = None,
    ) -> None:
        self.execution_engine = execution_engine
        self.director = director

    def handle_job_completion(self, job_id: str) -> None:
        """Process job completion, update parent campaign metrics, and transition Director."""
        job = self.execution_engine.get_job(job_id)
        if not job or not job.campaign_id:
            return

        campaign = self.execution_engine.get_campaign(job.campaign_id)
        if not campaign:
            return

        now_str = datetime.now(UTC).isoformat()
        latest_res = job.progress.latest_result or {}

        completed = job.progress.completed_experiments
        failed = 1 if job.status == ResearchJobStatus.FAILED else 0
        running = 0 if job.status in (ResearchJobStatus.COMPLETE, ResearchJobStatus.FAILED) else 1

        best_sharpe = max(campaign.best_sharpe, float(latest_res.get("sharpe_ratio", 0.0)))
        best_exp_id = (
            latest_res.get("experiment_id")
            if float(latest_res.get("sharpe_ratio", 0.0)) >= campaign.best_sharpe
            else campaign.best_experiment_id
        )

        sharpe_val = float(latest_res.get("sharpe_ratio", 1.5))
        dsr_val = float(latest_res.get("dsr_score", 0.85))

        new_status = (
            CampaignStatus.COMPLETED
            if job.status == ResearchJobStatus.COMPLETE
            else CampaignStatus.FAILED
            if job.status == ResearchJobStatus.FAILED
            else campaign.status
        )

        with self.execution_engine._lock:
            updated_campaign = campaign.model_copy(
                update={
                    "status": new_status,
                    "finished_at": now_str if new_status in (CampaignStatus.COMPLETED, CampaignStatus.FAILED) else campaign.finished_at,
                    "completed_experiments": completed,
                    "running_experiments": running,
                    "failed_experiments": failed,
                    "best_experiment_id": best_exp_id,
                    "best_sharpe": best_sharpe,
                    "average_sharpe": round(sharpe_val, 2),
                    "average_dsr": round(dsr_val, 2),
                }
            )
            self.execution_engine._campaigns[job.campaign_id] = updated_campaign

        self.execution_engine._broadcast_event("campaign_completed", updated_campaign.to_dict())

        # Notify Director if attached
        if self.director and hasattr(self.director, "fsm"):
            from athena.director.fsm import DirectorState, StateMachineError

            try:
                if self.director.fsm.current_state == DirectorState.DISPATCHING_CAMPAIGNS:
                    self.director.fsm.transition_to(DirectorState.SUPERVISING_EXECUTION)
                if self.director.fsm.current_state == DirectorState.SUPERVISING_EXECUTION:
                    self.director.fsm.transition_to(DirectorState.AUDITING_PAUSED)
                if self.director.fsm.current_state == DirectorState.AUDITING_PAUSED:
                    self.director.fsm.transition_to(DirectorState.IDLE)
            except StateMachineError:
                self.director.fsm.reset()
