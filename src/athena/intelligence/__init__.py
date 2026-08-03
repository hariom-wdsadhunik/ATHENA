"""ATHENA v2 Research Intelligence & Alpha Discovery Engine (ENG-15).

Provides automated feature importance analysis (permutation & SHAP), parameter sensitivity sweeps,
market regime robustness probing, auto-hypothesis generation, intelligent experiment recommendation,
and statistical confidence leaderboards.
"""

from athena.intelligence.discovery import (
    ExperimentRecommender,
    HypothesisGenerator,
    ResearchLeaderboard,
)
from athena.intelligence.feature_importance import (
    AbstractFeatureImportance,
    PermutationImportanceEngine,
    ShapAdapter,
    ShapValuesResult,
)
from athena.intelligence.models import (
    FeatureImportanceResult,
    GeneratedHypothesis,
    LeaderboardEntry,
    RecommendationPlan,
    RobustnessResult,
    SensitivityCurve,
    SensitivityPoint,
)
from athena.intelligence.sensitivity import MarketRegimeRobustnessEngine, ParameterSensitivityEngine

__all__ = [
    "AbstractFeatureImportance",
    "ExperimentRecommender",
    "FeatureImportanceResult",
    "GeneratedHypothesis",
    "HypothesisGenerator",
    "LeaderboardEntry",
    "MarketRegimeRobustnessEngine",
    "ParameterSensitivityEngine",
    "PermutationImportanceEngine",
    "RecommendationPlan",
    "ResearchLeaderboard",
    "RobustnessResult",
    "SensitivityCurve",
    "SensitivityPoint",
    "ShapAdapter",
    "ShapValuesResult",
]
