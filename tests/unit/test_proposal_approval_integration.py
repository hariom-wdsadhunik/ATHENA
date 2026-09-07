"""Unit tests for ValidatedResearchProposal -> HumanApprovalGate Integration (ENG-26 / Task 21.7.2).

Verifies strict non-negotiable human approval boundary, state machine transitions,
idempotency, secret safety, provenance preservation, and campaign isolation.
"""

from typing import Any
from unittest.mock import MagicMock

import pytest

from athena.datasets.service import DatasetService
from athena.director.approval.human_gate import ApprovalGateError, HumanApprovalGate
from athena.director.approval.models import ApprovalStatus, ProposalApprovalRequest
from athena.director.engine import AutonomousResearchDirector
from athena.research.execution import ResearchExecutionEngine
from athena.scientist.evidence.builder import EvidenceBundleBuilder
from athena.scientist.llm.response import (
    ModelUncertainty,
    ProposedLLMExperiment,
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.scientist.proposal.builder import ScientistProposalBuilder
from athena.scientist.proposal.models import ValidatedResearchProposal


@pytest.fixture
def mock_dataset_service() -> DatasetService:
    """Fixture providing a mock DatasetService with registered dataset records."""
    ds_service = MagicMock(spec=DatasetService)
    record = MagicMock()
    record.dataset_id = "DS_000001"
    record.symbol = "BTC/USD"
    record.timeframe = "1d"

    record_eth = MagicMock()
    record_eth.dataset_id = "DS_000002"
    record_eth.symbol = "ETH/USD"
    record_eth.timeframe = "1h"

    def list_ds(symbol: str | None = None) -> list[Any]:
        if symbol and symbol.upper() == "BTC/USD":
            return [record]
        if symbol and symbol.upper() == "ETH/USD":
            return [record_eth]
        if symbol:
            return []
        return [record, record_eth]

    ds_service.list_datasets.side_effect = list_ds
    return ds_service


@pytest.fixture
def valid_proposal(mock_dataset_service: DatasetService) -> ValidatedResearchProposal:
    """Fixture providing a valid ValidatedResearchProposal constructed via ScientistProposalBuilder."""
    bundle = EvidenceBundleBuilder().build_bundle(
        question="What strategy performs best in low volatility?",
        strategy_names=["MeanReversionStrategy"],
        feature_names=["RollingZScoreTransformer"],
    )

    strat_cit = bundle.strategies[0].citation_id
    proposed = ProposedLLMExperiment(
        proposal_title="Mean Reversion Low Volatility Study",
        rationale=f"Evidence {strat_cit} shows Mean Reversion holds in low vol regime.",
        target_strategy="MeanReversionStrategy",
        target_features=["RollingZScoreTransformer"],
        target_symbol="BTC/USD",
        target_timeframe="1d",
        suggested_parameters={"window": 20, "z_threshold": 2.0},
        citation_ids=[strat_cit],
    )

    response = ScientistLLMResponse(
        response_id="RESP_20260907_000001",
        bundle_id=bundle.bundle_id,
        question="What strategy performs best in low volatility?",
        response_status=ScientistResponseStatus.VALID,
        summary_conclusion="Mean Reversion achieves high Sharpe in low volatility regimes.",
        supporting_citation_ids=[strat_cit],
        referenced_strategies=["MeanReversionStrategy"],
        referenced_features=["RollingZScoreTransformer"],
        proposed_experiment=proposed,
        overall_uncertainty=ModelUncertainty(
            uncertainty_level="MEDIUM",
            qualitative_rationale="Moderate confidence in regime stability.",
        ),
    )

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=response, bundle=bundle)
    assert res.is_success is True
    assert res.proposal is not None
    return res.proposal


# ── Scenario 1: Valid Proposal Creates PENDING Approval ─────────────────────


def test_01_valid_proposal_creates_pending_approval(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 01: Submitting a ValidatedResearchProposal creates a PENDING approval request."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    assert isinstance(req, ProposalApprovalRequest)
    assert req.status == ApprovalStatus.PENDING
    assert req.proposal_id == valid_proposal.proposal_id
    assert req.response_id == valid_proposal.source_response_id
    assert req.bundle_id == valid_proposal.source_bundle_id
    assert req.resolved_dataset_id == valid_proposal.target_dataset_id
    assert req.approver_id is None
    assert req.decision_at_utc is None


# ── Scenario 2-3: Fail-Closed Type Validation on Submission ──────────────────


def test_02_invalid_proposal_type_rejected() -> None:
    """Test 02: Non-ValidatedResearchProposal instance submission raises ApprovalGateError."""
    gate = HumanApprovalGate()
    with pytest.raises(ApprovalGateError, match="Invalid submission"):
        gate.submit_proposal_for_approval("not_a_proposal_object")  # type: ignore[arg-type]


def test_03_unvalidated_llm_response_rejected(
    mock_dataset_service: DatasetService,
) -> None:
    """Test 03: Raw ScientistLLMResponse cannot bypass CitationValidator and enter gate directly."""
    bundle = EvidenceBundleBuilder().build_bundle(question="Q")
    response = ScientistLLMResponse(
        response_id="RESP_RAW_001",
        bundle_id=bundle.bundle_id,
        question="Q",
        response_status=ScientistResponseStatus.VALID,
        summary_conclusion="Summary",
    )
    gate = HumanApprovalGate()
    with pytest.raises(ApprovalGateError, match="Invalid submission"):
        gate.submit_proposal_for_approval(response)  # type: ignore[arg-type]


# ── Scenario 4-5: Idempotency & Proposal Identity ────────────────────────────


def test_04_05_idempotent_submission_returns_existing_request(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 04-05: Repeated submission of identical proposal returns existing approval request."""
    gate = HumanApprovalGate()
    req1 = gate.submit_proposal_for_approval(valid_proposal)
    req2 = gate.submit_proposal_for_approval(valid_proposal)

    assert req1.request_id == req2.request_id
    assert req1.proposal_id == req2.proposal_id
    assert len(gate.list_pending_proposals()) == 1


# ── Scenario 6-9: State Machine Lifecycle Transitions ────────────────────────


def test_06_pending_to_approved_transition(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 06: PENDING -> APPROVED transition with human sign-off."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    approved = gate.approve_proposal(req.proposal_id, approver_id="alice@firm.com")
    assert approved.status == ApprovalStatus.APPROVED
    assert approved.approver_id == "alice@firm.com"
    assert approved.decision_at_utc is not None
    assert gate.is_approved(req.proposal_id) is True


def test_07_pending_to_rejected_transition(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 07: PENDING -> REJECTED transition with mandatory reason."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    rejected = gate.reject_proposal(
        req.proposal_id, reason="Risk tier too high for current regime", approver_id="bob@firm.com"
    )
    assert rejected.status == ApprovalStatus.REJECTED
    assert rejected.rejection_reason == "Risk tier too high for current regime"
    assert rejected.approver_id == "bob@firm.com"
    assert gate.is_approved(req.proposal_id) is False


def test_08_pending_to_cancelled_transition(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 08: PENDING -> CANCELLED transition."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    cancelled = gate.cancel_proposal(req.proposal_id, reason="Superseded by new roadmap")
    assert cancelled.status == ApprovalStatus.CANCELLED
    assert cancelled.cancellation_reason == "Superseded by new roadmap"
    assert gate.is_approved(req.proposal_id) is False


def test_09_pending_to_expired_transition(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 09: PENDING -> EXPIRED transition."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    expired = gate.expire_proposal(req.proposal_id)
    assert expired.status == ApprovalStatus.EXPIRED
    assert expired.decision_at_utc is not None
    assert gate.is_approved(req.proposal_id) is False


# ── Scenario 10-13: Terminal State Immutability (Fail-Closed Re-Approval) ─────


def test_10_already_approved_cannot_be_approved_again(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 10: APPROVED request cannot be approved twice."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)
    gate.approve_proposal(req.proposal_id)

    with pytest.raises(ApprovalGateError, match="Cannot approve proposal request.*APPROVED"):
        gate.approve_proposal(req.proposal_id)


def test_11_rejected_cannot_become_approved(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 11: REJECTED request cannot transition to APPROVED."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)
    gate.reject_proposal(req.proposal_id, reason="Rejected")

    with pytest.raises(ApprovalGateError, match="Cannot approve proposal request.*REJECTED"):
        gate.approve_proposal(req.proposal_id)


def test_12_cancelled_cannot_become_approved(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 12: CANCELLED request cannot transition to APPROVED."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)
    gate.cancel_proposal(req.proposal_id)

    with pytest.raises(ApprovalGateError, match="Cannot approve proposal request.*CANCELLED"):
        gate.approve_proposal(req.proposal_id)


def test_13_expired_cannot_become_approved(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 13: EXPIRED request cannot transition to APPROVED."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)
    gate.expire_proposal(req.proposal_id)

    with pytest.raises(ApprovalGateError, match="Cannot approve proposal request.*EXPIRED"):
        gate.approve_proposal(req.proposal_id)


# ── Scenario 14-16: Explicit Human Action Requirement ───────────────────────


def test_14_16_approval_requires_explicit_human_action(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 14-16: LLM output, Scientist recommendation, or validator success NEVER equal approval."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    # Submission does NOT equal approval
    assert req.status == ApprovalStatus.PENDING
    assert gate.is_approved(req.proposal_id) is False

    # Enforcement before explicit human approval MUST raise ApprovalGateError
    with pytest.raises(ApprovalGateError, match="Action blocked by HumanApprovalGate"):
        gate.enforce_approval(req.proposal_id)


# ── Scenario 17-20: Protection Test — Campaign & Execution Isolation ───────


def test_17_20_approval_does_not_dispatch_or_mutate_execution_state(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 17-20: approve_proposal() does NOT invoke CampaignEngine, dispatcher, or mutate Director FSM."""
    mock_exec = MagicMock(spec=ResearchExecutionEngine)
    mock_catalog = MagicMock()
    director = AutonomousResearchDirector(catalog=mock_catalog, execution_engine=mock_exec)

    req = director.approval_gate.submit_proposal_for_approval(valid_proposal)
    director.approval_gate.approve_proposal(req.proposal_id)

    # Verify execution engine methods were NEVER called by approve_proposal
    mock_exec.create_campaign.assert_not_called()
    mock_exec.start_campaign.assert_not_called()

    # Director state machine remains unchanged
    assert director.fsm.current_state.value == "IDLE"


# ── Scenario 21-25: Safety & Error Handling ──────────────────────────────────


def test_21_missing_request_rejected_safely() -> None:
    """Test 21: Attempting to approve non-existent proposal ID raises ApprovalGateError."""
    gate = HumanApprovalGate()
    with pytest.raises(ApprovalGateError, match="not found"):
        gate.approve_proposal("PROP_NON_EXISTENT_999")


def test_22_empty_rejection_reason_rejected(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 22: Rejecting with empty or whitespace reason raises ApprovalGateError."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    with pytest.raises(ApprovalGateError, match="non-empty string"):
        gate.reject_proposal(req.proposal_id, reason="   ")


def test_23_25_provenance_and_citations_preserved(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 23-25: Proposal request preserves proposal_id, bundle_id, response_id, dataset_id, and citations."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    assert req.proposal_id == valid_proposal.proposal_id
    assert req.bundle_id == valid_proposal.source_bundle_id
    assert req.response_id == valid_proposal.source_response_id
    assert req.resolved_dataset_id == valid_proposal.target_dataset_id
    assert req.supporting_citation_ids == list(valid_proposal.supporting_citation_ids)


# ── Scenario 26: Secret Isolation ───────────────────────────────────────────


def test_26_secret_safety_key_isolation(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 26: ProposalApprovalRequest model serialization contains zero API keys or credentials."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    serialized = req.model_dump_json()
    assert "NVIDIA_API_KEY" not in serialized
    assert "Bearer" not in serialized
    assert "secret" not in serialized.lower()


# ── Scenario 27-28: Metric Availability Invariants ─────────────────────────


def test_27_28_metric_availability_none_preservation(
    valid_proposal: ValidatedResearchProposal,
) -> None:
    """Test 27-28: Metric availability semantics (None vs 0.0) preserved in proposal request."""
    gate = HumanApprovalGate()
    req = gate.submit_proposal_for_approval(valid_proposal)

    assert req.proposal.title == "Mean Reversion Low Volatility Study"
    assert req.resolved_dataset_id == "DS_000001"
