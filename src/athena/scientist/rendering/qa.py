"""Research Q&A generator for AI Research Scientist (ENG-19).

Provides template-driven literature-style synthesis backed by empirical evidence citations.
"""

from datetime import UTC, datetime

from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import Citation, ScientistAnswer, ScientistQuery
from athena.scientist.query.contradiction_analyzer import ContradictionAnalyzer
from athena.scientist.query.graph_querier import KnowledgeGraphQuerier
from athena.scientist.rendering.explainer import ConfidenceExplainer


class ResearchQA:
    """Synthesizes zero-hallucination research Q&A answers with inline citations."""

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
        self.explainer = ConfidenceExplainer()

    def answer_query(self, query: ScientistQuery) -> ScientistAnswer:
        """Process research query and generate zero-hallucination ScientistAnswer."""
        # 1. Retrieve evidence citations
        citations = self.retriever.search_evidence(
            strategy_name=query.target_strategy,
            symbol=query.target_symbol,
            timeframe=query.target_timeframe,
            limit=query.max_citations,
        )

        # 2. Retrieve findings
        findings_citations: list[Citation] = []
        if self.knowledge_engine and self.knowledge_engine._built:
            matching_findings = self.knowledge_engine.search(query.query_text)
            if not matching_findings:
                matching_findings = self.knowledge_engine.get_findings()[:5]
            if self.graph_querier:
                findings_citations = self.graph_querier.get_finding_citations(
                    matching_findings
                )

        # 3. Retrieve contradictions
        contradictions_citations: list[Citation] = []
        if self.knowledge_engine and self.knowledge_engine._built:
            contras = self.knowledge_engine.get_contradictions()
            for c in contras[:3]:
                analysis = self.contradiction_analyzer.analyze_contradiction(c)
                if analysis:
                    contradictions_citations.extend(analysis.citations)

        # 4. Construct Markdown Answer via deterministic template
        markdown = self._synthesize_answer_markdown(
            query=query,
            citations=citations,
            findings_citations=findings_citations,
            contradictions_citations=contradictions_citations,
        )

        # Calculate overall confidence score based on empirical evidence
        confidence_score = 0.50
        if citations:
            dsrs = [c.metrics_snapshot.get("deflated_sharpe_ratio", 0.0) for c in citations]
            confidence_score = min(1.0, max(0.1, sum(dsrs) / len(dsrs)))

        breakdown = {
            "empirical_evidence_count": len(citations),
            "findings_count": len(findings_citations),
            "contradictions_count": len(contradictions_citations),
            "overall_confidence": round(confidence_score, 4),
        }

        now = datetime.now(tz=UTC).isoformat()
        return ScientistAnswer(
            query=query,
            answer_markdown=markdown,
            confidence_score=round(confidence_score, 4),
            confidence_breakdown=breakdown,
            supporting_citations=citations + findings_citations,
            contradicting_citations=contradictions_citations,
            proposals=[],
            generated_at_utc=now,
        )

    def _synthesize_answer_markdown(
        self,
        query: ScientistQuery,
        citations: list[Citation],
        findings_citations: list[Citation],
        contradictions_citations: list[Citation],
    ) -> str:
        lines: list[str] = [
            "# Quantitative Research Synthesis Report",
            f"**Query**: *\"{query.query_text}\"*\n",
            "## 1. Empirical Evidence Overview\n",
        ]

        if not citations:
            lines.append(
                "No direct empirical experiment records matching the requested query parameters were found in the catalog.\n"
            )
        else:
            lines.append(f"Retrieved {len(citations)} supporting empirical experiment records:\n")
            for c in citations:
                lines.append(f"- [{c.citation_id}]: {c.description}")
            lines.append("")

        if findings_citations:
            lines.append("## 2. Institutional Knowledge Findings\n")
            for f in findings_citations:
                lines.append(f"- [{f.citation_id}]: {f.description}")
            lines.append("")

        if contradictions_citations:
            lines.append("## 3. Contradictory Evidence Audit\n")
            for c in contradictions_citations:
                lines.append(f"- [{c.citation_id}]: {c.description}")
            lines.append("")

        lines.append("## 4. Methodological Conclusion\n")
        if citations:
            top_cite = citations[0]
            lines.append(
                f"Based on empirical validation record [{top_cite.citation_id}], strategy exhibits "
                f"statistically evaluated performance snapshot: {top_cite.metrics_snapshot}. "
                "All assertions are strictly backed by empirical artifacts."
            )
        else:
            lines.append(
                "Insufficient empirical evidence to establish a definitive conclusion. "
                "Recommend executing initial baseline quantitative trials."
            )

        return "\n".join(lines)
