"""Domain models for Scientist -> Experiment Proposal Bridge (ENG-25 / Task 21.7.1).

Defines strongly typed containers for validated research proposals prior to human approval.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from athena.scientist.citation.validator import CitationValidationStatus
from athena.scientist.llm.response import ModelUncertainty
from athena.scientist.models import ExperimentProposal


class ProposalBuildStatus(StrEnum):
    """Status classification for Scientist proposal construction."""

    SUCCESS = "SUCCESS"
    REJECTED_INVALID_RESPONSE = "REJECTED_INVALID_RESPONSE"
    REJECTED_CITATION_VALIDATION_FAILED = "REJECTED_CITATION_VALIDATION_FAILED"
    REJECTED_NO_PROPOSED_EXPERIMENT = "REJECTED_NO_PROPOSED_EXPERIMENT"
    REJECTED_INVALID_STRATEGY = "REJECTED_INVALID_STRATEGY"
    REJECTED_INVALID_FEATURE = "REJECTED_INVALID_FEATURE"
    REJECTED_DATASET_UNRESOLVED = "REJECTED_DATASET_UNRESOLVED"
    REJECTED_MALFORMED_PARAMETERS = "REJECTED_MALFORMED_PARAMETERS"


class ValidatedResearchProposal(BaseModel):
    """Immutable, strongly typed research proposal converted from a validated LLM response.

    Contains full provenance, grounded citation tracking, resolved dataset identity,
    and canonical ExperimentProposal payload for downstream HumanApprovalGate sign-off.
    """

    model_config = ConfigDict(frozen=True)

    proposal_id: str = Field(description="Deterministic unique proposal identifier")
    source_response_id: str = Field(description="ID of the source ScientistLLMResponse")
    source_bundle_id: str = Field(description="ID of the grounding EvidenceBundle")
    question: str = Field(description="Original research question being addressed")
    title: str = Field(description="Descriptive title of proposed experiment")
    rationale: str = Field(description="Theoretical or empirical rationale for proposal")
    target_strategy: str = Field(description="Target strategy identifier confirmed in registry")
    target_features: list[str] = Field(
        default_factory=list, description="Target feature transformer identifiers confirmed in registry"
    )
    suggested_parameters: dict[str, Any] = Field(
        default_factory=dict, description="Validated strategy hyperparameter options"
    )
    target_symbol: str = Field(description="Target asset symbol")
    target_timeframe: str = Field(description="Target timeframe")
    target_dataset_id: str = Field(description="Canonical resolved dataset_id from DatasetService")
    supporting_citation_ids: list[str] = Field(
        default_factory=list, description="Supporting citation IDs"
    )
    contradicting_citation_ids: list[str] = Field(
        default_factory=list, description="Contradicting citation IDs"
    )
    overall_uncertainty: ModelUncertainty = Field(
        default_factory=ModelUncertainty, description="Qualitative model uncertainty"
    )
    citation_validation_status: CitationValidationStatus = Field(
        description="Outcome status of CitationValidator gate"
    )
    experiment_proposal: ExperimentProposal = Field(
        description="Canonical ATHENA ExperimentProposal payload"
    )
    created_at: str = Field(
        default_factory=lambda: datetime.now(tz=UTC).isoformat(),
        description="UTC timestamp of proposal construction",
    )


class ProposalBuildResult(BaseModel):
    """Immutable outcome of ScientistProposalBuilder operation."""

    model_config = ConfigDict(frozen=True)

    status: ProposalBuildStatus = Field(description="Build execution status classification")
    is_success: bool = Field(description="True if proposal was successfully built and validated")
    proposal: ValidatedResearchProposal | None = Field(
        default=None, description="Constructed ValidatedResearchProposal if is_success is True"
    )
    errors: list[str] = Field(default_factory=list, description="List of rejection reasons or errors")
    warnings: list[str] = Field(default_factory=list, description="Non-fatal warnings")
