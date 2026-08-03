"""ATHENA v2 Research Catalog and Experiment Management Engine.

Provides persistent registration, indexing, searching, sorting, filtering, side-by-side comparison,
composite/Pareto ranking, duplicate detection, reproducibility verification, and multi-format export
across quantitative research experiments.
"""

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.comparison import ExperimentComparisonEngine
from athena.catalog.duplicates import DuplicateDetectionEngine
from athena.catalog.exporters import CatalogExporter
from athena.catalog.models import (
    ComparisonMatrix,
    DuplicateMatch,
    ExperimentRecord,
    MetricComparison,
    RankedExperiment,
    RankingResult,
    ReproducibilityResult,
)
from athena.catalog.ranking import ExperimentRankingEngine
from athena.catalog.registry import CatalogError, ExperimentRegistry
from athena.catalog.reproducibility import ReproducibilityVerifier

__all__ = [
    "CatalogError",
    "CatalogExporter",
    "ComparisonMatrix",
    "DuplicateDetectionEngine",
    "DuplicateMatch",
    "ExperimentCatalog",
    "ExperimentComparisonEngine",
    "ExperimentRankingEngine",
    "ExperimentRecord",
    "ExperimentRegistry",
    "MetricComparison",
    "RankedExperiment",
    "RankingResult",
    "ReproducibilityResult",
    "ReproducibilityVerifier",
]
