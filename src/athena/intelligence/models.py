"""Pydantic data models for ATHENA v2 Research Intelligence & Alpha Discovery Engine (ENG-15).

Defines typed schemas for Feature Importance, Sensitivity Curves, Generated Hypotheses,
Recommendation Plans, and Statistical Leaderboards.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FeatureImportanceResult(BaseModel):
    """Result container for out-of-sample feature importance calculation."""

    model_config = ConfigDict(frozen=True)

    metric_name: str
    feature_names: list[str]
    importance_scores: dict[str, float]  # feature_name -> mean performance drop
    std_errors: dict[str, float]         # feature_name -> std error across permutations
    p_values: dict[str, float]           # feature_name -> permutation test p-value


class SensitivityPoint(BaseModel):
    """Single evaluation point along a parameter sensitivity curve."""

    model_config = ConfigDict(frozen=True)

    parameter_value: float
    metrics: dict[str, float]


class SensitivityCurve(BaseModel):
    """Sensitivity curve for a single strategy or transformer hyperparameter."""

    model_config = ConfigDict(frozen=True)

    parameter_name: str
    baseline_value: float
    points: list[SensitivityPoint] = Field(default_factory=list)
    stability_score: float                # Metric derivative stability (0.0 to 1.0)
    breakdown_point: float | None = None  # Parameter value where Sharpe drops <= 0.0


class RobustnessResult(BaseModel):
    """Robustness evaluation output under synthetic noise or regime stress."""

    model_config = ConfigDict(frozen=True)

    baseline_sharpe: float
    stressed_sharpe: float
    degradation_pct: float
    robustness_score: float  # 0.0 (fragile) to 1.0 (ultra-robust)
    notes: list[str] = Field(default_factory=list)


class GeneratedHypothesis(BaseModel):
    """Auto-generated research hypothesis for candidate experiment execution."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str
    target_symbol: str
    strategy_name: str
    proposed_transformers: list[dict[str, Any]]
    proposed_parameters: dict[str, Any]
    rationale: str
    expected_information_gain: float


class RecommendationPlan(BaseModel):
    """Prioritized recommendation plan for quantitative experiments."""

    model_config = ConfigDict(frozen=True)

    recommendation_id: str
    hypotheses: list[GeneratedHypothesis] = Field(default_factory=list)
    priority_order: list[str] = Field(default_factory=list)


class LeaderboardEntry(BaseModel):
    """Single entry in the statistical confidence research leaderboard."""

    model_config = ConfigDict(frozen=True)

    rank: int
    experiment_id: str
    strategy_name: str
    symbol: str
    sharpe_ratio: float
    probabilistic_sharpe_ratio: float
    deflated_sharpe_ratio: float
    p_value: float
    is_statistically_significant: bool
    confidence_score: float
