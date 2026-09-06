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

        completed = max(campaign.completed_experiments, job.progress.completed_experiments)
        failed = campaign.failed_experiments + (1 if job.status == ResearchJobStatus.FAILED else 0)
        running = max(0, campaign.running_experiments - 1)

        sharpe_raw = latest_res.get("sharpe_ratio")
        dsr_raw = latest_res.get("dsr_score")

        sharpe_val: float | None = float(sharpe_raw) if sharpe_raw is not None else None
        dsr_val: float | None = float(dsr_raw) if dsr_raw is not None else None

        best_sharpe = campaign.best_sharpe
        best_exp_id = campaign.best_experiment_id

        if sharpe_val is not None and (best_sharpe is None or sharpe_val >= best_sharpe):
            best_sharpe = round(sharpe_val, 2)
            best_exp_id = latest_res.get("experiment_id", campaign.best_experiment_id)

        avg_sharpe = round(sharpe_val, 2) if sharpe_val is not None else campaign.average_sharpe
        avg_dsr = round(dsr_val, 2) if dsr_val is not None else campaign.average_dsr

        # Scientific Integrity: Campaign is COMPLETED only when completed >= total_experiments
        if job.status == ResearchJobStatus.FAILED and completed == 0:
            new_status = CampaignStatus.FAILED
        elif completed >= campaign.total_experiments:
            new_status = CampaignStatus.COMPLETED
        else:
            new_status = CampaignStatus.RUNNING

        updated_campaign = campaign.model_copy(
            update={
                "status": new_status,
                "finished_at": now_str if new_status in (CampaignStatus.COMPLETED, CampaignStatus.FAILED) else campaign.finished_at,
                "completed_experiments": completed,
                "running_experiments": running,
                "failed_experiments": failed,
                "best_experiment_id": best_exp_id,
                "best_sharpe": best_sharpe,
                "average_sharpe": avg_sharpe,
                "average_dsr": avg_dsr,
            }
        )

        # Thread-safe update via public method
        self.execution_engine.update_campaign(updated_campaign)

        # Notify Director FSM only when NO other campaigns are running
        if self.director and hasattr(self.director, "fsm"):
            from athena.director.fsm import DirectorState, StateMachineError

            active_campaigns = [
                c for c in self.execution_engine.list_campaigns()
                if c.status == CampaignStatus.RUNNING
            ]
            if not active_campaigns:
                try:
                    if self.director.fsm.current_state == DirectorState.DISPATCHING_CAMPAIGNS:
                        self.director.fsm.transition_to(DirectorState.SUPERVISING_EXECUTION)
                    if self.director.fsm.current_state == DirectorState.SUPERVISING_EXECUTION:
                        self.director.fsm.transition_to(DirectorState.AUDITING_PAUSED)
                    if self.director.fsm.current_state == DirectorState.AUDITING_PAUSED:
                        self.director.fsm.transition_to(DirectorState.IDLE)
                except StateMachineError:
                    self.director.fsm.reset()
