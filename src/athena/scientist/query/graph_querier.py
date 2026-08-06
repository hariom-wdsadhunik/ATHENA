"""Knowledge graph querier for AI Research Scientist (ENG-19).

Provides graph path traversal, sub-graph extraction, and research gap discovery
over the ResearchKnowledgeGraph.
"""

from typing import Any

from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import Finding, KnowledgeNode
from athena.scientist.models import Citation


class KnowledgeGraphQuerier:
    """Traverses ResearchKnowledgeGraph to discover paths, relationships, and research gaps."""

    def __init__(self, graph: ResearchKnowledgeGraph) -> None:
        self.graph = graph

    def get_finding_citations(self, findings: list[Finding]) -> list[Citation]:
        """Convert synthesized Finding models to Citation objects."""
        citations: list[Citation] = []
        for f in findings:
            desc = (
                f"Finding {f.finding_id} [{f.finding_type}]: {f.claim} "
                f"(Confidence={f.confidence_score:.2f}, BF10={f.bayes_factor_aggregate:.2f})"
            )
            citations.append(
                Citation(
                    citation_id=f.finding_id,
                    citation_type="finding",
                    description=desc,
                    sha256_hash="fnd_" + f.finding_id.lower(),
                    metrics_snapshot={
                        "confidence_score": f.confidence_score,
                        "bayes_factor_aggregate": f.bayes_factor_aggregate,
                    },
                )
            )
        return citations

    def find_nodes_by_type(self, node_type: str) -> list[KnowledgeNode]:
        """Return graph nodes of specified type (e.g. 'finding', 'experiment')."""
        return [n for n in self.graph.nodes() if n.node_type == node_type]

    def get_related_nodes(self, node_id: str) -> list[dict[str, Any]]:
        """Return incoming and outgoing neighbor nodes with edge metadata."""
        neighbors: list[dict[str, Any]] = []
        for edge in self.graph.edges():
            if edge.source_id == node_id:
                target_node = self.graph._nodes.get(edge.target_id)
                if target_node:
                    neighbors.append(
                        {
                            "direction": "outgoing",
                            "relation": edge.relation_type,
                            "node": target_node.model_dump(),
                        }
                    )
            elif edge.target_id == node_id:
                source_node = self.graph._nodes.get(edge.source_id)
                if source_node:
                    neighbors.append(
                        {
                            "direction": "incoming",
                            "relation": edge.relation_type,
                            "node": source_node.model_dump(),
                        }
                    )
        return neighbors

    def discover_untested_gaps(self, all_strategies: list[str], all_symbols: list[str]) -> list[dict[str, str]]:
        """Identify (strategy, symbol) pairs present in catalog/strategies but not tested in graph."""
        tested_pairs: set[tuple[str, str]] = set()
        for node in self.graph.nodes():
            if node.node_type == "experiment":
                strat = str(node.attributes.get("strategy_name", ""))
                sym = str(node.attributes.get("symbol", ""))
                if strat and sym:
                    tested_pairs.add((strat, sym))

        gaps: list[dict[str, str]] = []
        for strat in all_strategies:
            for sym in all_symbols:
                if (strat, sym) not in tested_pairs:
                    gaps.append({"strategy_name": strat, "symbol": sym})
        return gaps
