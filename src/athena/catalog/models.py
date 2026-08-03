"""Pydantic data models for ATHENA v2 Research Catalog and Experiment Management.

Defines typed schemas for Experiment Records, Comparison Matrices, Ranking Results,
Duplicate Matches, and Reproducibility Verification.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExperimentRecord(BaseModel):
    """Canonical data record for a completed experiment in the research catalog."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str
    timestamp_utc: str
    symbol: str
    timeframe: str
    strategy_name: str
    strategy_params: dict[str, Any] = Field(default_factory=dict)
    validation_method: str
    execution_time_seconds: float
    git_commit_hash: str
    dataset_sha256: str
    config_sha256: str
    metrics: dict[str, float] = Field(default_factory=dict)
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class MetricComparison(BaseModel):
    """Single metric comparison row across N experiments."""

    model_config = ConfigDict(frozen=True)

    metric_name: str
    values: dict[str, float]  # experiment_id -> float value
    best_experiment_id: str
    worst_experiment_id: str


class ComparisonMatrix(BaseModel):
    """Side-by-side comparison matrix for N experiments."""

    model_config = ConfigDict(frozen=True)

    experiment_ids: list[str]
    metrics_comparison: list[MetricComparison] = Field(default_factory=list)
    summary_notes: list[str] = Field(default_factory=list)


class RankedExperiment(BaseModel):
    """Single ranked experiment with composite score and Pareto status."""

    model_config = ConfigDict(frozen=True)

    rank: int
    experiment_id: str
    composite_score: float
    is_pareto_efficient: bool
    metrics: dict[str, float] = Field(default_factory=dict)


class RankingResult(BaseModel):
    """Result of experiment ranking analysis."""

    model_config = ConfigDict(frozen=True)

    scoring_weights: dict[str, float]
    ranked_experiments: list[RankedExperiment] = Field(default_factory=list)
    pareto_efficient_ids: list[str] = Field(default_factory=list)


class DuplicateMatch(BaseModel):
    """Match details for duplicate or near-duplicate experiment detection."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str
    matched_experiment_id: str
    match_type: str  # 'exact_sha256' or 'config_similarity'
    similarity_score: float  # 1.0 for exact, 0.0 to 1.0 for similarity
    differing_keys: list[str] = Field(default_factory=list)


class ReproducibilityResult(BaseModel):
    """Verification output from automated experiment re-execution."""

    model_config = ConfigDict(frozen=True)

    original_experiment_id: str
    reexecuted_experiment_id: str
    is_reproducible: bool
    config_sha256_matched: bool
    dataset_sha256_matched: bool
    metric_differences: dict[str, float] = Field(default_factory=dict)
    max_absolute_error: float
