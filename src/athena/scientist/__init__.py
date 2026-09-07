"""AI Research Scientist package for ATHENA v2 — Level 9 / 9.5.

Provides evidence-grounded quantitative research assistance, zero-hallucination Q&A,
contradiction analysis, information gain calculation, and experiment recommendations.
"""

from athena.scientist.citation import (
    CitationEngine,
    CitationValidationResult,
    CitationValidationStatus,
    CitationValidator,
    ClaimValidationDetail,
    MetricClaimValidationDetail,
    UncitedEvidenceError,
)
from athena.scientist.evidence import (
    BundleBoundsMetadata,
    EvidenceBundle,
    EvidenceBundleBounds,
    EvidenceBundleBuilder,
    EvidenceRetriever,
)
from athena.scientist.fallback import DeterministicScientist
from athena.scientist.integration.campaign_adapter import CampaignScientistAdapter
from athena.scientist.integration.workspace_adapter import WorkspaceScientistAdapter
from athena.scientist.llm import NVIDIAProvider
from athena.scientist.llm.response import (
    ClaimType,
    MetricClaim,
    ModelUncertainty,
    ProposedLLMExperiment,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
    UncertaintyLevel,
)
from athena.scientist.models import (
    Citation,
    ContradictionAnalysis,
    ExperimentProposal,
    InformationGainEstimate,
    ResearchPlan,
    ScientistAnswer,
    ScientistQuery,
)
from athena.scientist.proposal import (
    ProposalBuildResult,
    ProposalBuildStatus,
    ScientistProposalBuilder,
    ValidatedResearchProposal,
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
    "CitationValidationResult",
    "CitationValidationStatus",
    "CitationValidator",
    "ClaimType",
    "ClaimValidationDetail",
    "ConfidenceExplainer",
    "ContradictionAnalysis",
    "ContradictionAnalyzer",
    "DeterministicScientist",
    "EvidenceBundle",
    "EvidenceBundleBounds",
    "EvidenceBundleBuilder",
    "EvidenceRetriever",
    "ExperimentProposal",
    "InformationGainEstimate",
    "InformationGainEstimator",
    "KnowledgeGraphQuerier",
    "MetricClaim",
    "MetricClaimValidationDetail",
    "ModelUncertainty",
    "NVIDIAProvider",
    "ProposalBuildResult",
    "ProposalBuildStatus",
    "ProposedLLMExperiment",
    "ResearchPlan",
    "ResearchQA",
    "ResearchReasoningEngine",
    "ScientistAnswer",
    "ScientistClaim",
    "ScientistLLMResponse",
    "ScientistProposalBuilder",
    "ScientistQuery",
    "ScientistRecommender",
    "ScientistResponseStatus",
    "UncertaintyLevel",
    "UncitedEvidenceError",
    "ValidatedResearchProposal",
    "WorkspaceScientistAdapter",
]
