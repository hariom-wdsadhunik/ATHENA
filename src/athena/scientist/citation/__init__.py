"""Citation engine and deterministic verification gate package for ATHENA AI Scientist."""

from athena.scientist.citation.engine import CitationEngine, UncitedEvidenceError
from athena.scientist.citation.validator import (
    CitationValidationResult,
    CitationValidationStatus,
    CitationValidator,
    ClaimValidationDetail,
    MetricClaimValidationDetail,
)

__all__ = [
    "CitationEngine",
    "CitationValidationResult",
    "CitationValidationStatus",
    "CitationValidator",
    "ClaimValidationDetail",
    "MetricClaimValidationDetail",
    "UncitedEvidenceError",
]
