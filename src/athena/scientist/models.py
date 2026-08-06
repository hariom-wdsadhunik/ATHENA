"""Data schemas for AI Research Scientist (ENG-19).

Level 9 / 9.5 architecture models ensuring zero-hallucination,
evidence-grounded research synthesis and citation enforcement.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Immutable evidence citation referencing empirical source data."""

    citation_id: str
    citation_type: Literal["experiment", "finding", "campaign", "dataset"]
    description: str
    sha256_hash: str
    metrics_snapshot: dict[str, float] = Field(default_factory=dict)


class InformationGainEstimate(BaseModel):
    """Entropy reduction estimate for candidate experiment."""

    candidate_experiment_id: str
    strategy_name: str
    target_parameter: str
    prior_entropy: float
    posterior_entropy_expected: float
    information_gain_bits: float
    evoi_score: float


class ExperimentProposal(BaseModel):
    """Zero-hallucination proposal for next research trial."""

    proposal_id: str
    title: str
    rationale: str
    suggested_config: dict[str, Any]
    expected_information_gain: float
    composite_utility_score: float
    citations: list[Citation] = Field(default_factory=list)


class ContradictionAnalysis(BaseModel):
    """Root-cause decomposition of conflicting evidence."""

    contradiction_id: str
    strategy_name: str
    experiment_a: Citation
    experiment_b: Citation
    dsr_delta: float
    sharpe_delta: float
    primary_divergence_cause: Literal[
        "regime_mismatch",
        "sample_size_imbalance",
        "parameter_overfitting",
        "data_period_difference",
    ]
    detailed_explanation: str
    citations: list[Citation] = Field(default_factory=list)


class ScientistQuery(BaseModel):
    """User research query model."""

    query_text: str
    target_strategy: str | None = None
    target_symbol: str | None = None
    target_timeframe: str | None = None
    max_citations: int = 10


class ScientistAnswer(BaseModel):
    """Verified, zero-hallucination research answer."""

    query: ScientistQuery
    answer_markdown: str
    confidence_score: float
    confidence_breakdown: dict[str, float] = Field(default_factory=dict)
    supporting_citations: list[Citation] = Field(default_factory=list)
    contradicting_citations: list[Citation] = Field(default_factory=list)
    proposals: list[ExperimentProposal] = Field(default_factory=list)
    generated_at_utc: str


class ResearchPlan(BaseModel):
    """Bayesian campaign research plan containing proposed hypothesis queue."""

    plan_id: str
    campaign_name: str
    target_strategy: str
    hypotheses_proposals: list[ExperimentProposal] = Field(default_factory=list)
    expected_total_information_gain: float
    created_at: str
