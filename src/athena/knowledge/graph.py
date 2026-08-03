"""Research Knowledge Graph for ATHENA Knowledge Engine.

Implements a deterministic directed graph structure using adjacency maps
(pure Python dicts), serializable to JSON without external graph libraries.

Node Types: feature, strategy, regime, finding, experiment, campaign
Edge Relations: USES_FEATURE, TESTS_STRATEGY, SUPPORTED_BY, CONTRADICTED_BY, GENERATED
"""

import json
from pathlib import Path
from typing import Any

from athena.knowledge.models import (
    Finding,
    KnowledgeEdge,
    KnowledgeGraphSummary,
    KnowledgeNode,
)


class ResearchKnowledgeGraph:
    """Deterministic directed Knowledge Graph linking research entities and findings.

    Backed by pure Python adjacency maps for JSON-serializable determinism.
    No networkx dependency required.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, KnowledgeNode] = {}
        self._edges: list[KnowledgeEdge] = []

    # ── Node Management ─────────────────────────────────────────────────────

    def add_node(self, node: KnowledgeNode) -> None:
        """Add or overwrite a node in the graph."""
        self._nodes[node.node_id] = node

    def get_node(self, node_id: str) -> KnowledgeNode | None:
        """Retrieve a node by ID."""
        return self._nodes.get(node_id)

    def nodes(self) -> list[KnowledgeNode]:
        """Return all nodes as a list."""
        return list(self._nodes.values())

    # ── Edge Management ─────────────────────────────────────────────────────

    def add_edge(self, edge: KnowledgeEdge) -> None:
        """Add a directed edge to the graph."""
        self._edges.append(edge)

    def edges(self) -> list[KnowledgeEdge]:
        """Return all edges as a list."""
        return list(self._edges)

    # ── Graph Construction from Findings ────────────────────────────────────

    def build_from_findings(self, findings: list[Finding]) -> None:
        """Populate graph nodes and edges from a list of Research Findings."""
        for finding in findings:
            # Finding node
            finding_node_id = f"finding:{finding.finding_id}"
            self.add_node(
                KnowledgeNode(
                    node_id=finding_node_id,
                    node_type="finding",
                    label=finding.finding_id,
                    attributes={
                        "finding_type": finding.finding_type.value,
                        "claim": finding.claim,
                        "confidence_score": finding.confidence_score,
                        "bayes_factor_aggregate": finding.bayes_factor_aggregate,
                        "symbol": finding.symbol,
                        "timeframe": finding.timeframe,
                    },
                )
            )

            # Source experiment nodes and SUPPORTED_BY edges
            for exp_id in finding.source_experiment_ids:
                exp_node_id = f"experiment:{exp_id}"
                if exp_node_id not in self._nodes:
                    self.add_node(
                        KnowledgeNode(
                            node_id=exp_node_id,
                            node_type="experiment",
                            label=exp_id,
                            attributes={},
                        )
                    )
                self.add_edge(
                    KnowledgeEdge(
                        source_id=finding_node_id,
                        target_id=exp_node_id,
                        relation_type="SUPPORTED_BY",
                        weight=finding.confidence_score,
                    )
                )

            # Contradicting experiment nodes and CONTRADICTED_BY edges
            for exp_id in finding.contradicting_experiment_ids:
                exp_node_id = f"experiment:{exp_id}"
                if exp_node_id not in self._nodes:
                    self.add_node(
                        KnowledgeNode(
                            node_id=exp_node_id,
                            node_type="experiment",
                            label=exp_id,
                            attributes={},
                        )
                    )
                self.add_edge(
                    KnowledgeEdge(
                        source_id=finding_node_id,
                        target_id=exp_node_id,
                        relation_type="CONTRADICTED_BY",
                        weight=1.0 - finding.confidence_score,
                    )
                )

    # ── Graph Queries ────────────────────────────────────────────────────────

    def get_findings_nodes(self) -> list[KnowledgeNode]:
        """Return all finding-type nodes."""
        return [n for n in self._nodes.values() if n.node_type == "finding"]

    def get_contradictions_edges(self) -> list[KnowledgeEdge]:
        """Return all CONTRADICTED_BY edges."""
        return [e for e in self._edges if e.relation_type == "CONTRADICTED_BY"]

    def search_nodes(self, query: str) -> list[KnowledgeNode]:
        """Simple substring search over node labels and claim attributes."""
        query_lower = query.lower()
        results: list[KnowledgeNode] = []
        for node in self._nodes.values():
            if query_lower in node.label.lower():
                results.append(node)
                continue
            claim = str(node.attributes.get("claim", ""))
            if query_lower in claim.lower():
                results.append(node)
        return results

    def summary(self) -> KnowledgeGraphSummary:
        """Return topology summary metrics."""
        node_type_counts: dict[str, int] = {}
        for node in self._nodes.values():
            node_type_counts[node.node_type] = node_type_counts.get(node.node_type, 0) + 1
        return KnowledgeGraphSummary(
            total_nodes=len(self._nodes),
            total_edges=len(self._edges),
            node_types_count=node_type_counts,
            findings_count=node_type_counts.get("finding", 0),
            contradictions_count=len(self.get_contradictions_edges()),
        )

    # ── Serialization ────────────────────────────────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        """Serialize graph to dictionary for JSON export."""
        return {
            "nodes": [n.model_dump() for n in self._nodes.values()],
            "edges": [e.model_dump() for e in self._edges],
        }

    def save(self, path: Path) -> None:
        """Serialize and save graph to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, default=str),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: Path) -> "ResearchKnowledgeGraph":
        """Load graph from a previously saved JSON file."""
        data = json.loads(path.read_text(encoding="utf-8"))
        graph = cls()
        for node_dict in data.get("nodes", []):
            graph.add_node(KnowledgeNode(**node_dict))
        for edge_dict in data.get("edges", []):
            graph.add_edge(KnowledgeEdge(**edge_dict))
        return graph
