"""Research Reasoning Engine facade for AI Research Scientist (ENG-19).

Master facade orchestrating zero-hallucination research Q&A, evidence retrieval,
contradiction decomposition, information gain calculation, proposals, and citations.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.citation.engine import CitationEngine
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import (
    ContradictionAnalysis,
    ExperimentProposal,
    ResearchPlan,
    ScientistAnswer,
    ScientistQuery,
)
from athena.scientist.query.contradiction_analyzer import ContradictionAnalyzer
from athena.scientist.query.graph_querier import KnowledgeGraphQuerier
from athena.scientist.reasoning.bayesian_planner import BayesianResearchPlanner
from athena.scientist.reasoning.information_gain import InformationGainEstimator
from athena.scientist.reasoning.recommender import ScientistRecommender
from athena.scientist.rendering.explainer import ConfidenceExplainer
from athena.scientist.rendering.qa import ResearchQA


class ResearchReasoningEngine:
    """Master facade for ATHENA AI Research Scientist."""

    def __init__(
        self,
        catalog: ExperimentCatalog,
        knowledge_engine: KnowledgeEngine | None = None,
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine

        self.retriever = EvidenceRetriever(catalog=catalog)
        self.graph_querier = (
            KnowledgeGraphQuerier(knowledge_engine.get_graph())
            if knowledge_engine and knowledge_engine._built
            else None
        )
        self.contradiction_analyzer = ContradictionAnalyzer(catalog=catalog)
        self.ig_estimator = InformationGainEstimator()
        self.planner = BayesianResearchPlanner()
        self.recommender = ScientistRecommender(
            catalog=catalog, knowledge_engine=knowledge_engine
        )
        self.citation_engine = CitationEngine(
            catalog=catalog, knowledge_engine=knowledge_engine
        )
        self.qa_engine = ResearchQA(
            catalog=catalog, knowledge_engine=knowledge_engine
        )
        self.explainer = ConfidenceExplainer()

    def ask(self, query: ScientistQuery) -> ScientistAnswer:
        """Answer a research question with zero-hallucination evidence citations."""
        answer = self.qa_engine.answer_query(query)
        # Audit output text with CitationEngine
        self.citation_engine.audit_text(answer.answer_markdown, strict=False)
        return answer

    def propose_experiments(self, limit: int = 5) -> list[ExperimentProposal]:
        """Generate zero-hallucination experiment proposals."""
        return self.recommender.recommend_proposals(limit=limit)

    def analyze_contradictions(self) -> list[ContradictionAnalysis]:
        """Perform root-cause decomposition across all active contradictions."""
        if not self.knowledge_engine or not self.knowledge_engine._built:
            return []
        contras = self.knowledge_engine.get_contradictions()
        return self.contradiction_analyzer.analyze_all(contras)

    def create_research_plan(
        self,
        campaign_name: str,
        target_strategy: str,
        target_symbol: str,
        target_timeframe: str,
        parameter_space: dict[str, list[Any]],
    ) -> ResearchPlan:
        """Create a Bayesian campaign research plan based on information gain."""
        trial_count = len(self.catalog.registry.list_records())
        return self.planner.create_plan(
            campaign_name=campaign_name,
            target_strategy=target_strategy,
            target_symbol=target_symbol,
            target_timeframe=target_timeframe,
            parameter_space=parameter_space,
            existing_trial_count=trial_count,
        )
