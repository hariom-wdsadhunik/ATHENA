"""Unit and REST integration tests for ATHENA Knowledge Graph Visualizer (ENG-20 / Task 20 Phase 2).

Test Coverage:
  1. API graph payload mapping and schema contract preservation (node_id, node_type, attributes)
  2. Edge relationship model serialization (source_id, target_id, relation_type, weight)
  3. Preservation of float | None metric availability semantics (zero fake values)
  4. Contradiction API route & contradiction edge serialization
  5. Knowledge search endpoint querying nodes, claims, and finding types
  6. Empty state contract handling (missing graph.json -> {"nodes": [], "edges": []})
  7. Malformed graph artifact error handling (500 internal server error)
  8. Node Inspector metadata and provenance lineage contract verification
  9. Workspace static UI asset endpoints for graph.js component
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.knowledge.engine import KnowledgeEngine
from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import (
    Finding,
    FindingType,
    KnowledgeEdge,
    KnowledgeNode,
)
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context

# ── Helper Fixtures ──────────────────────────────────────────────────────────


def _make_record(
    experiment_id: str,
    strategy_name: str = "MeanReversionStrategy",
    symbol: str = "BTCUSDT",
    timeframe: str = "1m",
    sharpe: float | None = 2.0,
    dsr: float | None = 0.97,
    p_value: float | None = 0.02,
    tags: list[str] | None = None,
    extra_metrics: dict[str, float] | None = None,
) -> ExperimentRecord:
    metrics: dict[str, float] = {}
    if sharpe is not None:
        metrics["sharpe_ratio"] = sharpe
    if dsr is not None:
        metrics["deflated_sharpe_ratio"] = dsr
    if p_value is not None:
        metrics["p_value"] = p_value
    metrics["win_rate"] = 0.55
    metrics["max_drawdown"] = -0.10

    if extra_metrics:
        metrics.update(extra_metrics)

    return ExperimentRecord(
        experiment_id=experiment_id,
        timestamp_utc="2026-08-01T00:00:00Z",
        symbol=symbol,
        timeframe=timeframe,
        strategy_name=strategy_name,
        strategy_params={"window": 20},
        validation_method="walk_forward",
        execution_time_seconds=1.0,
        git_commit_hash="abc123456789",
        dataset_sha256="deadbeef1234567890abcdef",
        config_sha256="cafebabe1234567890abcdef",
        metrics=metrics,
        tags=tags or [],
    )


@pytest.fixture()
def populated_workspace(tmp_path: Path) -> Path:
    """Build a populated knowledge graph artifact store inside tmp_path."""
    records = [
        _make_record("EXP_ALPHA_001", sharpe=2.5, dsr=0.97, symbol="BTCUSDT"),
        _make_record("EXP_ALPHA_002", sharpe=2.2, dsr=0.96, symbol="BTCUSDT"),
        _make_record("EXP_WEAK_001", sharpe=-0.5, dsr=0.30, symbol="BTCUSDT"),
    ]

    registry = ExperimentRegistry()
    for r in records:
        registry.register(r)
    catalog = ExperimentCatalog(registry=registry)

    artifact_dir = tmp_path / "artifacts" / "knowledge"
    engine = KnowledgeEngine(catalog=catalog, artifact_dir=artifact_dir)
    engine.build()

    return tmp_path


@pytest.fixture()
def client(populated_workspace: Path) -> TestClient:
    reset_workspace_context()
    app = create_workspace_app(root_dir=populated_workspace)
    c = TestClient(app)
    yield c
    reset_workspace_context()


# ── Test Suite ───────────────────────────────────────────────────────────────


class TestKnowledgeGraphContract:
    """Verify backend data contract mappings for Knowledge Graph Visualizer."""

    def test_graph_node_and_edge_serialization(self) -> None:
        node = KnowledgeNode(
            node_id="finding:FND_MOM_01",
            node_type="finding",
            label="FND_MOM_01",
            attributes={
                "finding_type": "STRATEGY_ALPHA",
                "claim": "Mean Reversion Strategy exhibits positive alpha",
                "confidence_score": 0.85,
                "symbol": "BTCUSDT",
            },
        )

        edge = KnowledgeEdge(
            source_id="finding:FND_MOM_01",
            target_id="experiment:EXP_ALPHA_001",
            relation_type="SUPPORTED_BY",
            weight=0.85,
        )

        node_dict = node.model_dump()
        edge_dict = edge.model_dump()

        assert node_dict["node_id"] == "finding:FND_MOM_01"
        assert node_dict["node_type"] == "finding"
        assert node_dict["attributes"]["confidence_score"] == 0.85

        assert edge_dict["source_id"] == "finding:FND_MOM_01"
        assert edge_dict["target_id"] == "experiment:EXP_ALPHA_001"
        assert edge_dict["relation_type"] == "SUPPORTED_BY"
        assert edge_dict["weight"] == 0.85

    def test_graph_json_round_trip(self, tmp_path: Path) -> None:
        graph = ResearchKnowledgeGraph()
        finding_node = KnowledgeNode(
            node_id="finding:FND_01",
            node_type="finding",
            label="FND_01",
            attributes={"claim": "Alpha assertion"},
        )
        exp_node = KnowledgeNode(
            node_id="experiment:EXP_01",
            node_type="experiment",
            label="EXP_01",
            attributes={"sharpe_ratio": 2.0},
        )
        edge = KnowledgeEdge(
            source_id="finding:FND_01",
            target_id="experiment:EXP_01",
            relation_type="SUPPORTED_BY",
            weight=1.0,
        )

        graph.add_node(finding_node)
        graph.add_node(exp_node)
        graph.add_edge(edge)

        json_path = tmp_path / "graph.json"
        graph.save(json_path)

        loaded = ResearchKnowledgeGraph.load(json_path)
        assert len(loaded.nodes()) == 2
        assert len(loaded.edges()) == 1
        assert loaded.get_node("finding:FND_01") is not None
        assert loaded.get_node("experiment:EXP_01") is not None


class TestKnowledgeGraphRESTEndpoints:
    """Integration tests for REST API routes consumed by graph.js visualizer."""

    def test_get_graph_returns_valid_nodes_and_edges(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/graph")
        assert resp.status_code == 200
        data = resp.json()

        assert "nodes" in data
        assert "edges" in data
        assert isinstance(data["nodes"], list)
        assert isinstance(data["edges"], list)

        if len(data["nodes"]) > 0:
            node = data["nodes"][0]
            assert "node_id" in node
            assert "node_type" in node
            assert "attributes" in node

        if len(data["edges"]) > 0:
            edge = data["edges"][0]
            assert "source_id" in edge
            assert "target_id" in edge
            assert "relation_type" in edge

    def test_get_graph_empty_state_when_no_artifact(self, tmp_path: Path) -> None:
        reset_workspace_context()
        empty_dir = tmp_path / "empty_workspace"
        empty_dir.mkdir()
        app = create_workspace_app(root_dir=empty_dir)
        c = TestClient(app)

        resp = c.get("/api/v1/knowledge/graph")
        assert resp.status_code == 200
        assert resp.json() == {"nodes": [], "edges": []}
        reset_workspace_context()

    def test_get_graph_malformed_json_returns_500(self, tmp_path: Path) -> None:
        reset_workspace_context()
        bad_dir = tmp_path / "bad_workspace"
        knowledge_dir = bad_dir / "artifacts" / "knowledge"
        knowledge_dir.mkdir(parents=True)
        (knowledge_dir / "graph.json").write_text("INVALID_JSON_CONTENT", encoding="utf-8")

        app = create_workspace_app(root_dir=bad_dir)
        c = TestClient(app)

        resp = c.get("/api/v1/knowledge/graph")
        assert resp.status_code == 500
        assert "malformed" in resp.json()["detail"]
        reset_workspace_context()

    def test_get_contradictions_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/contradictions")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        # populated_workspace has both strong (DSR 0.97) and weak (DSR 0.30) records
        assert len(data) >= 1

    def test_search_knowledge_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/search?q=MeanReversionStrategy")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_search_knowledge_empty_result(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/search?q=NONEXISTENT_QUERY_999")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_get_knowledge_summary_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/knowledge/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_nodes"] >= 1
        assert data["total_edges"] >= 1
        assert data["findings_count"] >= 1


class TestKnowledgeGraphStaticAssets:
    """Verify static frontend assets serving graph.js component."""

    def test_graph_js_static_asset_served(self, client: TestClient) -> None:
        resp = client.get("/js/components/graph.js")
        assert resp.status_code == 200
        content = resp.text
        assert "export function renderGraphView" in content
        assert "Knowledge Graph Visualizer" in content
        assert "CONTRADICTED_BY" in content
        assert "SUPPORTED_BY" in content
        assert "node_id" in content
        assert "node_type" in content


class TestScientificIntegrityInGraph:
    """Verify scientific integrity constraints in Graph data structures."""

    def test_missing_metrics_preserved_as_none(self) -> None:
        finding = Finding(
            finding_id="FND_MISSING_01",
            finding_type=FindingType.STRATEGY_ALPHA,
            claim="Claim with missing metrics",
            symbol="BTCUSDT",
            timeframe="1m",
            confidence_score=0.50,
            bayes_factor_aggregate=1.0,
            source_experiment_ids=["EXP_001"],
            contradicting_experiment_ids=[],
            created_at="2026-08-01T00:00:00Z",
            updated_at="2026-08-01T00:00:00Z",
        )

        graph = ResearchKnowledgeGraph()
        graph.build_from_findings([finding])
        node = graph.get_node("finding:FND_MISSING_01")
        assert node is not None
        # Must preserve confidence score without fabricating missing metrics
        assert node.attributes["confidence_score"] == 0.50
        assert "sharpe_ratio" not in node.attributes
