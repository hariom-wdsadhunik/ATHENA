"""Research Knowledge Engine package for ATHENA v2 — Level 8.5.

Provides long-term institutional memory synthesized deterministically
from completed experiment records and campaign findings.

Architecture Level: 8.5 (between Campaign Level 8 and Workspace Level 9)
"""

from athena.knowledge.aggregator import EvidenceAggregator
from athena.knowledge.confidence import ConfidenceScorer
from athena.knowledge.contradiction import ContradictionDetector, ContradictionRecord
from athena.knowledge.engine import KnowledgeEngine
from athena.knowledge.extractor import FindingExtractor
from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import (
    Finding,
    FindingType,
    KnowledgeEdge,
    KnowledgeGraphSummary,
    KnowledgeNode,
)

__all__ = [
    "ContradictionDetector",
    "ContradictionRecord",
    "ConfidenceScorer",
    "EvidenceAggregator",
    "Finding",
    "FindingExtractor",
    "FindingType",
    "KnowledgeEdge",
    "KnowledgeEngine",
    "KnowledgeGraphSummary",
    "KnowledgeNode",
    "ResearchKnowledgeGraph",
]
