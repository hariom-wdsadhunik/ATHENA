"""AI Research Scientist package for ATHENA v2 — Level 9 / 9.5.

Provides evidence-grounded quantitative research assistance, zero-hallucination Q&A,
contradiction analysis, information gain calculation, and experiment recommendations.
"""

from athena.scientist.citation.engine import CitationEngine, UncitedEvidenceError
from athena.scientist.evidence import (
    BundleBoundsMetadata,
    EvidenceBundle,
    EvidenceBundleBounds,
    EvidenceBundleBuilder,
    EvidenceRetriever,
)
from athena.scientist.integration.campaign_adapter import CampaignScientistAdapter
from athena.scientist.integration.workspace_adapter import WorkspaceScientistAdapter
from athena.scientist.models import (
    Citation,
    ContradictionAnalysis,
    ExperimentProposal,
    InformationGainEstimate,
    ResearchPlan,
    ScientistAnswer,
    ScientistQuery,
)
from athena.scientist.query.contradiction_analyzer import ContradictionAnalyzer
from athena.scientist.query.graph_querier import KnowledgeGraphQuerier
from athena.scientist.reasoning.bayesian_planner import BayesianResearchPlanner
from athena.scientist.reasoning.engine import ResearchReasoningEngine
from athena.scientist.reasoning.information_gain import InformationGainEstimator
from athena.scientist.reasoning.recommender import ScientistRecommender
from athena.scientist.rendering.explainer import ConfidenceExplainer
from athena.scientist.rendering.qa import ResearchQA

__all__ = [
    "BayesianResearchPlanner",
    "BundleBoundsMetadata",
    "CampaignScientistAdapter",
    "Citation",
    "CitationEngine",
    "ConfidenceExplainer",
    "ContradictionAnalysis",
    "ContradictionAnalyzer",
    "EvidenceBundle",
    "EvidenceBundleBounds",
    "EvidenceBundleBuilder",
    "EvidenceRetriever",
    "ExperimentProposal",
    "InformationGainEstimate",
    "InformationGainEstimator",
    "KnowledgeGraphQuerier",
    "ResearchPlan",
    "ResearchQA",
    "ResearchReasoningEngine",
    "ScientistAnswer",
    "ScientistQuery",
    "ScientistRecommender",
    "UncitedEvidenceError",
    "WorkspaceScientistAdapter",
]
