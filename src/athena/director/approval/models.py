"""Data models for Human Approval Gate in Autonomous Director (ENG-26 / Task 21.7.2).

Defines strongly typed approval request containers and lifecycle status state machine
bridging ValidatedResearchProposal to human approval sign-off.
"""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from athena.scientist.proposal.models import ValidatedResearchProposal


class ApprovalStatus(StrEnum):
    """Explicit lifecycle state machine statuses for human approval requests."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class ProposalApprovalRequest(BaseModel):
    """Immutable, strongly typed approval request container for a ValidatedResearchProposal."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field(default="1.0.0", description="Schema version identifier")
    request_id: str = Field(description="Unique SHA-256 approval request identifier (REQ_<hash[:12]>)")
    proposal_id: str = Field(description="Grounding ValidatedResearchProposal identifier (PROP_<hash[:12]>)")
    response_id: str = Field(description="Grounding ScientistLLMResponse identifier")
    bundle_id: str = Field(description="Grounding EvidenceBundle identifier")
    created_at_utc: str = Field(description="ISO 8601 UTC timestamp of creation")
    status: ApprovalStatus = Field(default=ApprovalStatus.PENDING, description="Current approval status")
    proposal: ValidatedResearchProposal = Field(description="Grounding immutable ValidatedResearchProposal snapshot")
    approver_id: str | None = Field(default=None, description="Explicit identity of human approver/reviewer")
    decision_at_utc: str | None = Field(default=None, description="ISO 8601 UTC timestamp of human decision")
    rejection_reason: str | None = Field(default=None, description="Explicit human rejection rationale")
    cancellation_reason: str | None = Field(default=None, description="Explicit cancellation rationale")
    supporting_citation_ids: list[str] = Field(default_factory=list, description="Preserved evidence citation IDs")
    resolved_dataset_id: str = Field(description="Verified dataset ID (DS_\\d{6})")

    @classmethod
    def create_pending(cls, proposal: ValidatedResearchProposal) -> "ProposalApprovalRequest":
        """Factory constructor for a new PENDING approval request from a ValidatedResearchProposal."""
        now_str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        req_id = f"REQ_{proposal.proposal_id.replace('PROP_', '')}"
        return cls(
            schema_version="1.0.0",
            request_id=req_id,
            proposal_id=proposal.proposal_id,
            response_id=proposal.source_response_id,
            bundle_id=proposal.source_bundle_id,
            created_at_utc=now_str,
            status=ApprovalStatus.PENDING,
            proposal=proposal,
            approver_id=None,
            decision_at_utc=None,
            rejection_reason=None,
            cancellation_reason=None,
            supporting_citation_ids=list(proposal.supporting_citation_ids),
            resolved_dataset_id=proposal.target_dataset_id,
        )
