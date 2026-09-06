"""Campaign Dispatcher Bridge for ATHENA v3 (Sprint 2 Task 3 Phase 2A).

Connects HumanApprovalGate token approvals directly to ResearchExecutionEngine
campaign creation and dispatching.
"""

import re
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
        self._dispatched_tokens: set[str] = set()

    def dispatch_approved_token(self, token: str) -> Campaign:
        """Enforce human approval and dispatch a campaign for the given token."""
        if token in self._dispatched_tokens:
            raise DispatcherBridgeError(
                f"Token '{token}' has already been dispatched. Single-use invariant enforced."
            )

        self.approval_gate.enforce_approval(token)

        request_info = self.approval_gate.get_request(token)
        if not request_info:
            raise DispatcherBridgeError(
                f"No pending or approved request found for token '{token}'"
            )

        details: dict[str, Any] = request_info.get("details", {})
        title: str = request_info.get("title", "Autonomous Research Objective")
        objective_id: str = request_info.get("objective_id", "OBJ_0001")

        # Resolve true registered dataset_id matching DS_\d{6}
        raw_ds = str(details.get("dataset_id") or details.get("symbol") or "")
        target_dataset_id: str | None = None

        if re.match(r"^DS_\d{6}$", raw_ds):
            target_dataset_id = raw_ds
        else:
            # Lookup registered dataset by symbol
            datasets = self.execution_engine.dataset_service.list_datasets(symbol=raw_ds)
            if datasets:
                target_dataset_id = datasets[0].dataset_id
            else:
                # Fallback: check if any datasets exist in registry
                all_ds = self.execution_engine.dataset_service.list_datasets()
                if all_ds:
                    target_dataset_id = all_ds[0].dataset_id
                else:
                    raise DispatcherBridgeError(
                        f"No registered dataset found matching symbol or ID '{raw_ds}'"
                    )

        strategy_name = details.get("strategy") or details.get("strategy_name") or "MeanReversionStrategy"
        total_exp = int(details.get("total_experiments", 10))

        campaign_data = {
            "name": f"Campaign - {title}",
            "description": f"Autonomous campaign executing research objective {objective_id}",
            "dataset_id": target_dataset_id,
            "strategy_name": strategy_name,
            "research_question": title,
            "total_experiments": total_exp,
            "notes": f"Dispatched via CampaignDispatcherBridge for token {token}",
            "tags": ["autonomous", "director", strategy_name],
        }

        campaign = self.execution_engine.create_campaign(campaign_data)
        self.execution_engine.start_campaign(campaign.campaign_id)
        self._dispatched_tokens.add(token)
        return campaign
