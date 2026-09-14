"""ATHENA Research Program R002 — Intraday Session Volatility Hierarchy.

Public API exporting core models, session building, statistical testing,
block-preserving bootstrap, and master orchestrator.
"""

from athena.research.r002.bootstrap import StationaryBlockBootstrap
from athena.research.r002.hierarchy import classify_hierarchy_pattern
from athena.research.r002.models import (
    AlternativeType,
    BCaConfidenceInterval,
    BootstrapStatus,
    ContrastType,
    DatasetAnalysisResult,
    Gate1Result,
    Gate2Result,
    Gate3Result,
    Gate4Result,
    GateStatus,
    HierarchyPattern,
    PercentileConfidenceInterval,
    R002StudyResult,
    SessionTriplet,
    TestStatus,
    WilcoxonContrastResult,
)
from athena.research.r002.orchestrator import (
    CONFIRMATORY_DATASET_IDS,
    SECONDARY_4H_DATASET_IDS,
    R002Orchestrator,
)
from athena.research.r002.robustness import (
    evaluate_gate1_symbol_generalization,
    evaluate_gate2_timeframe_stability,
    evaluate_gate3_temporal_split,
    evaluate_gate4_regime_invariance,
)
from athena.research.r002.session_builder import (
    R002SessionBuilder,
    get_expected_session_bars,
)
from athena.research.r002.stats import (
    calculate_nsr,
    holm_bonferroni_adjustment,
    paired_wilcoxon_signed_rank,
)

__all__ = [
    "AlternativeType",
    "BCaConfidenceInterval",
    "BootstrapStatus",
    "CONFIRMATORY_DATASET_IDS",
    "ContrastType",
    "DatasetAnalysisResult",
    "Gate1Result",
    "Gate2Result",
    "Gate3Result",
    "Gate4Result",
    "GateStatus",
    "HierarchyPattern",
    "PercentileConfidenceInterval",
    "R002Orchestrator",
    "R002SessionBuilder",
    "R002StudyResult",
    "SECONDARY_4H_DATASET_IDS",
    "SessionTriplet",
    "StationaryBlockBootstrap",
    "TestStatus",
    "WilcoxonContrastResult",
    "calculate_nsr",
    "classify_hierarchy_pattern",
    "evaluate_gate1_symbol_generalization",
    "evaluate_gate2_timeframe_stability",
    "evaluate_gate3_temporal_split",
    "evaluate_gate4_regime_invariance",
    "get_expected_session_bars",
    "holm_bonferroni_adjustment",
    "paired_wilcoxon_signed_rank",
]
