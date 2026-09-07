"""Human Approval Gate for Autonomous Research Director (ENG-20 / ENG-26 / Task 21.7.2).

Enforces mandatory human sign-off before campaign dispatch or deployment.
Strictly isolates LLM research reasoning from campaign execution.
Zero live trading invariant strictly enforced.
"""

import hashlib
from datetime import UTC, datetime
from typing import Any

from athena.core.exceptions import AthenaError
from athena.director.approval.models import ApprovalStatus, ProposalApprovalRequest
from athena.scientist.proposal.models import ValidatedResearchProposal


class ApprovalGateError(AthenaError):
    """Exception raised when an unauthorized action is attempted without approval."""


class HumanApprovalGate:
    """Enforces mandatory human sign-off for research execution."""

    def __init__(self) -> None:
        self._pending_approvals: dict[str, dict[str, Any]] = {}
        self._approved_tokens: set[str] = set()
        self._proposal_requests: dict[str, ProposalApprovalRequest] = {}
        self._request_id_to_proposal_id: dict[str, str] = {}

    # ── Proposal Approval Integration (Task 21.7.2) ───────────────────────────

    def submit_proposal_for_approval(
        self, proposal: ValidatedResearchProposal
    ) -> ProposalApprovalRequest:
        """Submit a ValidatedResearchProposal for human approval.

        Args:
            proposal: Strongly typed, verified ValidatedResearchProposal.

        Returns:
            ProposalApprovalRequest container with status PENDING (or existing request if idempotent).

        Raises:
            ApprovalGateError: If proposal is invalid or not a ValidatedResearchProposal instance.
        """
        # 1. Fail-closed type validation
        if not isinstance(proposal, ValidatedResearchProposal):
            raise ApprovalGateError(
                f"Invalid submission: Expected ValidatedResearchProposal instance, got '{type(proposal).__name__}'."
            )

        pid = proposal.proposal_id
        if not pid or not pid.startswith("PROP_"):
            raise ApprovalGateError(
                f"Invalid proposal identity: proposal_id '{pid}' must start with 'PROP_'."
            )

        # 2. Idempotency Check: Return existing request if already submitted
        if pid in self._proposal_requests:
            return self._proposal_requests[pid]

        # 3. Create PENDING ProposalApprovalRequest
        req = ProposalApprovalRequest.create_pending(proposal)
        self._proposal_requests[pid] = req
        self._request_id_to_proposal_id[req.request_id] = pid
        return req

    def get_proposal_request(self, proposal_id_or_request_id: str) -> ProposalApprovalRequest | None:
        """Retrieve ProposalApprovalRequest by proposal_id (PROP_...) or request_id (REQ_...)."""
        key = proposal_id_or_request_id
        if key in self._proposal_requests:
            return self._proposal_requests[key]

        target_pid = self._request_id_to_proposal_id.get(key)
        if target_pid and target_pid in self._proposal_requests:
            return self._proposal_requests[target_pid]

        return None

    def approve_proposal(
        self, proposal_id_or_request_id: str, approver_id: str | None = None
    ) -> ProposalApprovalRequest:
        """Explicitly approve a pending ProposalApprovalRequest with human sign-off.

        Args:
            proposal_id_or_request_id: Identifier of the proposal (PROP_...) or request (REQ_...).
            approver_id: Optional explicit identity of the human approver.

        Returns:
            Updated ProposalApprovalRequest with status APPROVED.

        Raises:
            ApprovalGateError: If request is not found or is not in PENDING state.
        """
        req = self.get_proposal_request(proposal_id_or_request_id)
        if req is None:
            raise ApprovalGateError(
                f"Proposal approval request '{proposal_id_or_request_id}' not found."
            )

        if req.status != ApprovalStatus.PENDING:
            raise ApprovalGateError(
                f"Cannot approve proposal request '{req.proposal_id}' in state '{req.status.value}'. "
                f"Only PENDING requests can be approved."
            )

        now_str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated_req = req.model_copy(
            update={
                "status": ApprovalStatus.APPROVED,
                "approver_id": approver_id or "human_operator",
                "decision_at_utc": now_str,
            }
        )

        self._proposal_requests[req.proposal_id] = updated_req
        self._approved_tokens.add(req.proposal_id)
        self._approved_tokens.add(req.request_id)
        return updated_req

    def reject_proposal(
        self,
        proposal_id_or_request_id: str,
        reason: str,
        approver_id: str | None = None,
    ) -> ProposalApprovalRequest:
        """Explicitly reject a pending ProposalApprovalRequest with human sign-off.

        Args:
            proposal_id_or_request_id: Identifier of the proposal (PROP_...) or request (REQ_...).
            reason: Mandatory non-empty rejection rationale.
            approver_id: Optional explicit identity of the human reviewer.

        Returns:
            Updated ProposalApprovalRequest with status REJECTED.

        Raises:
            ApprovalGateError: If request is not found, reason is empty, or status is not PENDING.
        """
        if not reason or not reason.strip():
            raise ApprovalGateError("Rejection reason must be a non-empty string.")

        req = self.get_proposal_request(proposal_id_or_request_id)
        if req is None:
            raise ApprovalGateError(
                f"Proposal approval request '{proposal_id_or_request_id}' not found."
            )

        if req.status != ApprovalStatus.PENDING:
            raise ApprovalGateError(
                f"Cannot reject proposal request '{req.proposal_id}' in state '{req.status.value}'. "
                f"Only PENDING requests can be rejected."
            )

        now_str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated_req = req.model_copy(
            update={
                "status": ApprovalStatus.REJECTED,
                "approver_id": approver_id or "human_operator",
                "rejection_reason": reason.strip(),
                "decision_at_utc": now_str,
            }
        )

        self._proposal_requests[req.proposal_id] = updated_req
        return updated_req

    def cancel_proposal(
        self, proposal_id_or_request_id: str, reason: str = "Cancelled by human operator"
    ) -> ProposalApprovalRequest:
        """Cancel a pending ProposalApprovalRequest.

        Args:
            proposal_id_or_request_id: Identifier of the proposal (PROP_...) or request (REQ_...).
            reason: Optional cancellation rationale.

        Returns:
            Updated ProposalApprovalRequest with status CANCELLED.

        Raises:
            ApprovalGateError: If request is not found or status is not PENDING.
        """
        req = self.get_proposal_request(proposal_id_or_request_id)
        if req is None:
            raise ApprovalGateError(
                f"Proposal approval request '{proposal_id_or_request_id}' not found."
            )

        if req.status != ApprovalStatus.PENDING:
            raise ApprovalGateError(
                f"Cannot cancel proposal request '{req.proposal_id}' in state '{req.status.value}'. "
                f"Only PENDING requests can be cancelled."
            )

        now_str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated_req = req.model_copy(
            update={
                "status": ApprovalStatus.CANCELLED,
                "cancellation_reason": reason.strip(),
                "decision_at_utc": now_str,
            }
        )

        self._proposal_requests[req.proposal_id] = updated_req
        return updated_req

    def expire_proposal(self, proposal_id_or_request_id: str) -> ProposalApprovalRequest:
        """Mark a pending ProposalApprovalRequest as EXPIRED.

        Args:
            proposal_id_or_request_id: Identifier of the proposal (PROP_...) or request (REQ_...).

        Returns:
            Updated ProposalApprovalRequest with status EXPIRED.

        Raises:
            ApprovalGateError: If request is not found or status is not PENDING.
        """
        req = self.get_proposal_request(proposal_id_or_request_id)
        if req is None:
            raise ApprovalGateError(
                f"Proposal approval request '{proposal_id_or_request_id}' not found."
            )

        if req.status != ApprovalStatus.PENDING:
            raise ApprovalGateError(
                f"Cannot expire proposal request '{req.proposal_id}' in state '{req.status.value}'. "
                f"Only PENDING requests can be expired."
            )

        now_str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated_req = req.model_copy(
            update={
                "status": ApprovalStatus.EXPIRED,
                "decision_at_utc": now_str,
            }
        )

        self._proposal_requests[req.proposal_id] = updated_req
        return updated_req

    def list_pending_proposals(self) -> list[ProposalApprovalRequest]:
        """Return list of all PENDING ProposalApprovalRequest objects."""
        return [r for r in self._proposal_requests.values() if r.status == ApprovalStatus.PENDING]

    def list_all_proposals(self) -> list[ProposalApprovalRequest]:
        """Return list of all ProposalApprovalRequest objects across all states."""
        return list(self._proposal_requests.values())

    # ── Legacy Token-Based Approval Gate Methods (Backward Compatibility) ────

    def create_approval_request(
        self, objective_id: str, title: str, details: dict[str, Any]
    ) -> str:
        """Create a pending approval request for a ResearchObjective and return token."""
        token_src = f"{objective_id}:{title}:{details}"
        token = hashlib.sha256(token_src.encode("utf-8")).hexdigest()[:16]

        self._pending_approvals[token] = {
            "token": token,
            "objective_id": objective_id,
            "title": title,
            "details": details,
            "status": "PENDING",
        }
        return token

    def get_request(self, token: str) -> dict[str, Any] | None:
        """Retrieve approval request payload by token."""
        prop_req = self.get_proposal_request(token)
        if prop_req is not None:
            return {
                "token": prop_req.request_id,
                "objective_id": prop_req.proposal_id,
                "title": prop_req.proposal.title,
                "details": {
                    "proposal_id": prop_req.proposal_id,
                    "dataset_id": prop_req.resolved_dataset_id,
                    "strategy": prop_req.proposal.target_strategy,
                    "features": prop_req.proposal.target_features,
                    "suggested_parameters": prop_req.proposal.suggested_parameters,
                },
                "status": prop_req.status.value,
            }
        return self._pending_approvals.get(token)

    def approve(self, token: str, approver_id: str | None = None) -> bool:
        """Approve a pending request with human sign-off (single-use enforcement)."""
        prop_req = self.get_proposal_request(token)
        if prop_req is not None:
            if prop_req.status == ApprovalStatus.PENDING:
                self.approve_proposal(prop_req.proposal_id, approver_id=approver_id)
                return True
            return False

        if token in self._pending_approvals:
            req = self._pending_approvals[token]
            if req["status"] == "PENDING":
                req["status"] = "APPROVED"
                self._approved_tokens.add(token)
                return True
        return False

    def reject(self, token: str, reason: str = "Rejected by human operator") -> bool:
        """Reject a pending approval request."""
        prop_req = self.get_proposal_request(token)
        if prop_req is not None:
            if prop_req.status == ApprovalStatus.PENDING:
                self.reject_proposal(prop_req.proposal_id, reason=reason)
                return True
            return False

        if token in self._pending_approvals:
            req = self._pending_approvals[token]
            if req["status"] == "PENDING":
                req["status"] = "REJECTED"
                return True
        return False

    def is_approved(self, token: str) -> bool:
        """Check if a token or proposal_id has received valid human approval."""
        if token in self._approved_tokens:
            return True
        prop_req = self.get_proposal_request(token)
        if prop_req is not None:
            return prop_req.status == ApprovalStatus.APPROVED
        return False

    def enforce_approval(self, token: str) -> None:
        """Raise ApprovalGateError if token is not approved."""
        if not self.is_approved(token):
            raise ApprovalGateError(
                f"Action blocked by HumanApprovalGate: Token '{token}' requires explicit human sign-off."
            )

    def list_pending(self) -> list[dict[str, Any]]:
        """Return list of pending approval requests (including legacy and proposals)."""
        legacy_pending = [r for r in self._pending_approvals.values() if r["status"] == "PENDING"]
        proposal_pending = [
            {
                "token": r.request_id,
                "objective_id": r.proposal_id,
                "title": r.proposal.title,
                "details": {
                    "proposal_id": r.proposal_id,
                    "dataset_id": r.resolved_dataset_id,
                    "strategy": r.proposal.target_strategy,
                    "features": r.proposal.target_features,
                    "suggested_parameters": r.proposal.suggested_parameters,
                },
                "status": "PENDING",
            }
            for r in self._proposal_requests.values()
            if r.status == ApprovalStatus.PENDING
        ]
        return legacy_pending + proposal_pending
