"""Evidence retrieval and grounding bundle package for ATHENA AI Research Scientist."""

from athena.scientist.evidence.builder import EvidenceBundleBuilder
from athena.scientist.evidence.bundle import (
    BundleBoundsMetadata,
    CitationType,
    ContradictionEvidenceSummary,
    DatasetEvidenceSummary,
    EvidenceBundle,
    EvidenceBundleBounds,
    EvidenceProvenance,
    ExperimentEvidenceSummary,
    FeatureEvidenceSummary,
    FindingEvidenceSummary,
    StrategyEvidenceSummary,
)
from athena.scientist.evidence.retriever import EvidenceRetriever

__all__ = [
    "BundleBoundsMetadata",
    "CitationType",
    "ContradictionEvidenceSummary",
    "DatasetEvidenceSummary",
    "EvidenceBundle",
    "EvidenceBundleBounds",
    "EvidenceBundleBuilder",
    "EvidenceProvenance",
    "EvidenceRetriever",
    "ExperimentEvidenceSummary",
    "FeatureEvidenceSummary",
    "FindingEvidenceSummary",
    "StrategyEvidenceSummary",
]
