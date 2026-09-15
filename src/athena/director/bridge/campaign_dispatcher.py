"""Campaign Dispatcher Bridge for ATHENA v3 (ENG-28 / Task 21.7.3).

Connects APPROVED ValidatedResearchProposal requests from HumanApprovalGate
to ResearchExecutionEngine campaign creation and dispatching.
Enforces exact proposal immutability, dataset/strategy/feature integrity,
restart-resilient idempotency, and complete provenance tracking.
"""

import re
import threading
from typing import Any

from athena.core.exceptions import AthenaError
from athena.core.exceptions import DatasetUnavailableError as CoreDatasetUnavailableError
from athena.datasets.service import DatasetService
from athena.director.approval.human_gate import HumanApprovalGate
from athena.director.approval.models import ApprovalStatus
from athena.features import FEATURE_TRANSFORMER_REGISTRY
from athena.models.campaign import Campaign
from athena.research.execution import ResearchExecutionEngine
from athena.scientist.proposal.models import ValidatedResearchProposal
from athena.strategy import STRATEGY_REGISTRY


class DispatcherBridgeError(AthenaError):
    """Base exception raised when campaign dispatching fails."""


class ApprovalNotFoundError(DispatcherBridgeError):
    """Raised when an approval request for a proposal cannot be found."""


class ProposalNotApprovedError(DispatcherBridgeError):
    """Raised when attempting to dispatch a proposal that is not in APPROVED state."""


class ProposalMismatchError(DispatcherBridgeError):
    """Raised when proposal ID, bundle ID, or response ID does not align with approval request."""


class ProposalMutationError(DispatcherBridgeError):
    """Raised when a proposal provided for dispatch differs from the approved proposal snapshot."""


class DatasetUnavailableError(DispatcherBridgeError, CoreDatasetUnavailableError):
    """Raised when a proposal's dataset is missing from DatasetService or symbol/timeframe mismatches."""


class StrategyUnavailableError(DispatcherBridgeError):
    """Raised when a proposal's strategy is not registered in STRATEGY_REGISTRY."""


class FeatureUnavailableError(DispatcherBridgeError):
    """Raised when a proposal's feature transformer is not registered in FEATURE_TRANSFORMER_REGISTRY."""


class InvalidProposalParametersError(DispatcherBridgeError):
    """Raised when a proposal's strategy parameters are malformed or invalid."""


class CampaignDispatcherBridge:
    """Bridge orchestrating campaign creation and submission upon human approval of research proposals."""

    def __init__(
        self,
        execution_engine: ResearchExecutionEngine,
        approval_gate: HumanApprovalGate,
    ) -> None:
        self.execution_engine = execution_engine
        self.approval_gate = approval_gate
        self._dispatched_tokens: set[str] = set()
        self._dispatched_proposals: dict[str, Campaign] = {}
        self._lock = threading.RLock()

    def dispatch_approved_proposal(
        self,
        proposal_id_or_request_id: str,
        proposal: ValidatedResearchProposal | None = None,
    ) -> Campaign:
        """Enforce human approval and dispatch a campaign for an approved ValidatedResearchProposal.

        Args:
            proposal_id_or_request_id: Proposal identifier (PROP_...) or approval request identifier (REQ_...).
            proposal: Optional explicit ValidatedResearchProposal instance to verify against approved snapshot.

        Returns:
            Created or recovered Campaign instance.

        Raises:
            ApprovalNotFoundError: If request is not found.
            ProposalNotApprovedError: If request status is not APPROVED.
            ProposalMismatchError: If proposal structural IDs do not match request.
            ProposalMutationError: If provided proposal differs from approved snapshot.
            DatasetUnavailableError: If target dataset is missing or symbol/timeframe mismatches.
            StrategyUnavailableError: If target strategy is not registered.
            FeatureUnavailableError: If target feature transformer is not registered.
            InvalidProposalParametersError: If parameters dictionary is invalid.
            DispatcherBridgeError: For general dispatch execution failures.
        """
        with self._lock:
            # 1. Retrieve Approval Request
            req = self.approval_gate.get_proposal_request(proposal_id_or_request_id)
            if req is None:
                raise ApprovalNotFoundError(
                    f"Proposal approval request '{proposal_id_or_request_id}' not found."
                )

            # 2. Check Approval Lifecycle Status (APPROVED ONLY)
            if req.status != ApprovalStatus.APPROVED:
                raise ProposalNotApprovedError(
                    f"Cannot dispatch proposal request '{req.proposal_id}' in state '{req.status.value}'. "
                    f"Only APPROVED proposal requests can be dispatched."
                )

            # 3. Exact Content Mutation Verification
            approved_snap = req.proposal
            if proposal is not None:
                if proposal.proposal_id != approved_snap.proposal_id:
                    raise ProposalMismatchError(
                        f"Provided proposal ID '{proposal.proposal_id}' does not match approved proposal ID '{approved_snap.proposal_id}'."
                    )

                if proposal != approved_snap:
                    mutated_fields: list[str] = []
                    for field_name in approved_snap.__class__.model_fields:
                        if getattr(proposal, field_name) != getattr(approved_snap, field_name):
                            mutated_fields.append(field_name)

                    raise ProposalMutationError(
                        f"Dispatch rejected: Provided proposal '{proposal.proposal_id}' differs from approved snapshot. "
                        f"Mutated fields: {mutated_fields}."
                    )

            # 4. Idempotency Check (In-memory + Restart-resilient lookup)
            pid = req.proposal_id
            if pid in self._dispatched_proposals:
                return self._dispatched_proposals[pid]

            for existing in self.execution_engine.list_campaigns():
                if existing.proposal_id == pid or f"PROP_ID:{pid}" in existing.notes:
                    self._dispatched_proposals[pid] = existing
                    return existing

            # 5. Identity Alignment & Provenance Verification
            if req.proposal_id != req.proposal.proposal_id:
                raise ProposalMismatchError(
                    f"Request proposal_id '{req.proposal_id}' does not match snapshot proposal_id '{req.proposal.proposal_id}'."
                )

            if req.bundle_id != req.proposal.source_bundle_id:
                raise ProposalMismatchError(
                    f"Request bundle_id '{req.bundle_id}' does not match snapshot bundle_id '{req.proposal.source_bundle_id}'."
                )

            if req.response_id != req.proposal.source_response_id:
                raise ProposalMismatchError(
                    f"Request response_id '{req.response_id}' does not match snapshot response_id '{req.proposal.source_response_id}'."
                )

            if req.resolved_dataset_id != req.proposal.target_dataset_id:
                raise ProposalMismatchError(
                    f"Request resolved_dataset_id '{req.resolved_dataset_id}' does not match snapshot target_dataset_id '{req.proposal.target_dataset_id}'."
                )

            # 6. Dataset Integrity Verification (Strict: No DS_000001 fallback)
            ds_service: DatasetService = self.execution_engine.dataset_service
            matched_datasets = [
                ds for ds in ds_service.list_datasets() if ds.dataset_id == approved_snap.target_dataset_id
            ]

            if not matched_datasets:
                raise DatasetUnavailableError(
                    f"Target dataset '{approved_snap.target_dataset_id}' referenced by approved proposal '{pid}' "
                    f"is not registered in DatasetService."
                )

            ds_meta = matched_datasets[0]
            if ds_meta.symbol.upper() != approved_snap.target_symbol.upper():
                raise DatasetUnavailableError(
                    f"Target dataset '{ds_meta.dataset_id}' symbol '{ds_meta.symbol}' does not match "
                    f"approved proposal target symbol '{approved_snap.target_symbol}'."
                )

            if ds_meta.timeframe.lower() != approved_snap.target_timeframe.lower():
                raise DatasetUnavailableError(
                    f"Target dataset '{ds_meta.dataset_id}' timeframe '{ds_meta.timeframe}' does not match "
                    f"approved proposal target timeframe '{approved_snap.target_timeframe}'."
                )

            # 7. Strategy Integrity Verification (Strict: No default strategy substitution)
            target_strategy = approved_snap.target_strategy
            if not STRATEGY_REGISTRY.contains(target_strategy):
                raise StrategyUnavailableError(
                    f"Target strategy '{target_strategy}' referenced by approved proposal '{pid}' "
                    f"is not registered in STRATEGY_REGISTRY."
                )

            # 8. Feature Integrity Verification
            for feat in approved_snap.target_features:
                if not FEATURE_TRANSFORMER_REGISTRY.contains(feat):
                    raise FeatureUnavailableError(
                        f"Target feature transformer '{feat}' referenced by approved proposal '{pid}' "
                        f"is not registered in FEATURE_TRANSFORMER_REGISTRY."
                    )

            # 9. Parameter Integrity Verification
            params = approved_snap.suggested_parameters
            if not isinstance(params, dict):
                raise InvalidProposalParametersError(
                    f"Approved proposal '{pid}' suggested_parameters must be a dictionary, got '{type(params).__name__}'."
                )

            # 10. Experiment Configuration Integrity
            exp_config = approved_snap.experiment_proposal.suggested_config or {}
            exp_count_raw = exp_config.get("total_experiments") or params.get("total_experiments")
            if isinstance(exp_count_raw, (int, float)) and exp_count_raw > 0:
                total_experiments = int(exp_count_raw)
            else:
                raise InvalidProposalParametersError(
                    f"Approved proposal '{pid}' must specify a valid positive 'total_experiments' count."
                )

            # 11. Deterministic Campaign ID & Payload Construction
            cid = f"CMP_{pid.replace('PROP_', '')[:12]}"
            campaign_data = {
                "campaign_id": cid,
                "name": f"Campaign - {approved_snap.title}",
                "description": approved_snap.rationale,
                "dataset_id": approved_snap.target_dataset_id,
                "strategy_name": target_strategy,
                "research_question": approved_snap.question,
                "total_experiments": total_experiments,
                "notes": f"Dispatched via CampaignDispatcherBridge for approved proposal {pid} (REQ:{req.request_id}). PROP_ID:{pid}",
                "tags": ["autonomous", "proposal", target_strategy, approved_snap.target_symbol],
                "proposal_id": pid,
                "approval_request_id": req.request_id,
            }

            # 12. Create & Start Campaign
            camp = self.execution_engine.create_campaign(campaign_data)
            self.execution_engine.start_campaign(camp.campaign_id)

            self._dispatched_proposals[pid] = camp
            self._dispatched_tokens.add(pid)
            self._dispatched_tokens.add(req.request_id)
            return camp

    def dispatch_approved_token(self, token: str) -> Campaign:
        """Enforce human approval and dispatch a campaign for the given token (legacy or proposal token)."""
        with self._lock:
            # First, check if token corresponds to a ProposalApprovalRequest
            prop_req = self.approval_gate.get_proposal_request(token)
            if prop_req is not None:
                return self.dispatch_approved_proposal(prop_req.proposal_id)

            # Otherwise, execute legacy token flow
            if token in self._dispatched_tokens:
                raise DispatcherBridgeError(
                    f"Token '{token}' has already been dispatched. Single-use invariant enforced."
                )

            self.approval_gate.enforce_approval(token)

            request_info = self.approval_gate.get_request(token)
            if not request_info:
                raise ApprovalNotFoundError(
                    f"No pending or approved request found for token '{token}'"
                )

            details: dict[str, Any] = request_info.get("details", {})
            title: str = request_info.get("title", "Autonomous Research Objective")
            objective_id: str = request_info.get("objective_id", "OBJ_0001")

            raw_ds = str(details.get("dataset_id") or details.get("symbol") or "")
            target_dataset_id: str | None = None

            if re.match(r"^DS_\d{6}$", raw_ds):
                target_dataset_id = raw_ds
            else:
                datasets = self.execution_engine.dataset_service.list_datasets(symbol=raw_ds)
                if datasets:
                    target_dataset_id = datasets[0].dataset_id
                else:
                    all_ds = self.execution_engine.dataset_service.list_datasets()
                    if all_ds:
                        target_dataset_id = all_ds[0].dataset_id
                    else:
                        raise DatasetUnavailableError(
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
