"""Campaign Dispatcher Bridge for ATHENA v3 (Sprint 2 Task 3 Phase 2A).

Connects HumanApprovalGate token approvals directly to ResearchExecutionEngine
campaign creation and dispatching.
"""

from typing import Any

from athena.core.exceptions import AthenaError
from athena.director.approval.human_gate import HumanApprovalGate
from athena.models.campaign import Campaign
from athena.research.execution import ResearchExecutionEngine


class DispatcherBridgeError(AthenaError):
    """Exception raised when campaign dispatching fails."""


class CampaignDispatcherBridge:
    """Bridge orchestrating campaign creation and submission upon human approval."""

    def __init__(
        self,
        execution_engine: ResearchExecutionEngine,
        approval_gate: HumanApprovalGate,
    ) -> None:
        self.execution_engine = execution_engine
        self.approval_gate = approval_gate

    def dispatch_approved_token(self, token: str) -> Campaign:
        """Enforce human approval and dispatch a campaign for the given token."""
        self.approval_gate.enforce_approval(token)

        request_info = self.approval_gate._pending_approvals.get(token)
        if not request_info:
            raise DispatcherBridgeError(
                f"No pending or approved request found for token '{token}'"
            )

        details: dict[str, Any] = request_info.get("details", {})
        title: str = request_info.get("title", "Autonomous Research Objective")
        objective_id: str = request_info.get("objective_id", "OBJ_0001")

        campaign_data = {
            "name": f"Campaign - {title}",
            "description": f"Autonomous campaign executing research objective {objective_id}",
            "dataset_id": details.get("symbol", "DS_000001"),
            "strategy_name": details.get("strategy", "MeanReversionStrategy"),
            "research_question": title,
            "total_experiments": details.get("total_experiments", 10),
            "notes": f"Dispatched via CampaignDispatcherBridge for token {token}",
            "tags": ["autonomous", "director", details.get("strategy", "quant")],
        }

        campaign = self.execution_engine.create_campaign(campaign_data)
        self.execution_engine.start_campaign(campaign.campaign_id)
        return campaign
