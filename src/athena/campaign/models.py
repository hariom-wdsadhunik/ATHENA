"""Data structures and Pydantic models for ATHENA Research Campaigns."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class CampaignState(StrEnum):
    """Execution lifecycle state of a research campaign."""

    DRAFT = "DRAFT"
    INITIALIZED = "INITIALIZED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    TERMINATED = "TERMINATED"


class HypothesisStatus(StrEnum):
    """Statistical evaluation state of a research hypothesis."""

    UNTESTED = "UNTESTED"
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class ResearchQuestion(BaseModel):
    """Quantitative research query framing the campaign."""

    question_id: str = Field(description="Unique identifier for research question (e.g. Q_01)")
    text: str = Field(description="Formal text of quantitative research question")
    target_asset_class: str = Field(default="crypto", description="Asset class target")
    target_metrics: dict[str, float] = Field(
        default_factory=dict, description="Affirmative target threshold criteria"
    )


class Hypothesis(BaseModel):
    """Quantitative hypothesis under evaluation."""

    hypothesis_id: str = Field(description="Unique identifier for hypothesis (e.g. HYP_01)")
    parent_question_id: str = Field(description="Associated research question ID")
    description: str = Field(description="Description of core hypothesis premise")
    prior_probability: float = Field(default=0.50, ge=0.0, le=1.0, description="Bayesian prior P(H1)")
    current_posterior: float = Field(
        default=0.50, ge=0.0, le=1.0, description="Updated posterior conviction P(H1|D)"
    )
    bayes_factor_accumulated: float = Field(
        default=1.0, gt=0.0, description="Cumulative Bayes factor BF10"
    )
    status: HypothesisStatus = Field(default=HypothesisStatus.UNTESTED)
    experiment_config_templates: list[dict[str, Any]] = Field(
        default_factory=list, description="Parameter templates to instantiate trials"
    )
    dependent_hypothesis_ids: list[str] = Field(
        default_factory=list, description="Child hypothesis IDs dependent on this hypothesis"
    )


class CampaignConfig(BaseModel):
    """Configuration specification for instantiating a Research Campaign."""

    campaign_id: str = Field(description="Unique campaign ID (e.g. CMP_2026_ALPHA_01)")
    name: str = Field(description="Human readable campaign title")
    description: str = Field(default="", description="Detailed campaign research goal")
    questions: list[ResearchQuestion] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    max_parallel_trials: int = Field(default=4, ge=1, le=32)
    max_consecutive_failures: int = Field(default=5, ge=1)
    min_bayes_factor_prune: float = Field(default=0.10, gt=0.0)


class CampaignFailure(BaseModel):
    """Log record of an experiment trial execution failure."""

    failure_id: str
    trial_id: str
    hypothesis_id: str
    error_type: str
    error_message: str
    stack_trace: str
    timestamp: str


class CampaignRecord(BaseModel):
    """Complete persistent state record of a Research Campaign."""

    campaign_id: str
    name: str
    description: str
    state: CampaignState
    created_at: str
    updated_at: str
    questions: list[ResearchQuestion]
    hypotheses: list[Hypothesis]
    completed_trials: list[str]
    failed_trials: list[CampaignFailure]
    bayes_conviction_summary: dict[str, float]
