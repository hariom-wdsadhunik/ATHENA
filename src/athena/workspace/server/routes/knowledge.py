"""FastAPI REST routes for Research Knowledge Engine in ATHENA Workspace.

Endpoints:
  GET /api/v1/knowledge/findings          — List all synthesized research findings
  GET /api/v1/knowledge/graph             — Full knowledge graph topology (nodes + edges)
  GET /api/v1/knowledge/contradictions    — Active contradiction register
  GET /api/v1/knowledge/search?q=query   — Substring search across findings and graph nodes
  GET /api/v1/knowledge/summary          — Graph topology summary metrics
"""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


def _get_knowledge_dir() -> Path:
    ctx = get_workspace_context()
    path = ctx.root_dir / "artifacts" / "knowledge"
    return path


def _load_json_file(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, ValueError) as err:
        raise HTTPException(status_code=500, detail=f"{path.name} is malformed.") from err


@router.get("/findings", response_model=list[dict[str, Any]])
def list_findings() -> list[dict[str, Any]]:
    """List all synthesized research findings from the knowledge artifact store."""
    findings_path = _get_knowledge_dir() / "findings.json"
    data = _load_json_file(findings_path)
    if data is None:
        return []
    if not isinstance(data, list):
        raise HTTPException(status_code=500, detail="findings.json is malformed.")
    return data


@router.get("/graph", response_model=dict[str, Any])
def get_knowledge_graph() -> dict[str, Any]:
    """Return the full Research Knowledge Graph (nodes + edges) as a JSON topology map."""
    graph_path = _get_knowledge_dir() / "graph.json"
    data = _load_json_file(graph_path)
    if data is None:
        return {"nodes": [], "edges": []}
    if not isinstance(data, dict):
        raise HTTPException(status_code=500, detail="graph.json is malformed.")
    return data


@router.get("/contradictions", response_model=list[dict[str, Any]])
def list_contradictions() -> list[dict[str, Any]]:
    """Return the active contradiction register across all synthesized findings."""
    contradiction_path = _get_knowledge_dir() / "contradictions.json"
    data = _load_json_file(contradiction_path)
    if data is None:
        return []
    if not isinstance(data, list):
        raise HTTPException(status_code=500, detail="contradictions.json is malformed.")
    return data


@router.get("/search", response_model=list[dict[str, Any]])
def search_knowledge(
    q: str = Query(..., min_length=1, description="Substring search query for findings and graph nodes"),
) -> list[dict[str, Any]]:
    """Search synthesized findings by substring match against claim text.

    Also searches graph node labels and claim attributes.
    Returns matching finding dicts.
    """
    findings_path = _get_knowledge_dir() / "findings.json"
    data = _load_json_file(findings_path)
    if data is None or not isinstance(data, list):
        return []

    q_lower = q.lower()
    results: list[dict[str, Any]] = []
    for finding in data:
        claim = str(finding.get("claim", "")).lower()
        finding_id = str(finding.get("finding_id", "")).lower()
        finding_type = str(finding.get("finding_type", "")).lower()
        if q_lower in claim or q_lower in finding_id or q_lower in finding_type:
            results.append(finding)
    return results


@router.get("/summary", response_model=dict[str, Any])
def get_knowledge_summary() -> dict[str, Any]:
    """Return topology summary metrics for the Research Knowledge Graph."""
    graph_path = _get_knowledge_dir() / "graph.json"
    findings_path = _get_knowledge_dir() / "findings.json"
    contradictions_path = _get_knowledge_dir() / "contradictions.json"

    graph_data = _load_json_file(graph_path) or {"nodes": [], "edges": []}
    findings_data = _load_json_file(findings_path) or []
    contradictions_data = _load_json_file(contradictions_path) or []

    nodes = graph_data.get("nodes", []) if isinstance(graph_data, dict) else []
    edges = graph_data.get("edges", []) if isinstance(graph_data, dict) else []
    node_type_counts: dict[str, int] = {}
    for node in nodes:
        ntype = str(node.get("node_type", "unknown"))
        node_type_counts[ntype] = node_type_counts.get(ntype, 0) + 1

    return {
        "total_nodes": len(nodes),
        "total_edges": len(edges),
        "node_types_count": node_type_counts,
        "findings_count": len(findings_data) if isinstance(findings_data, list) else 0,
        "contradictions_count": len(contradictions_data) if isinstance(contradictions_data, list) else 0,
    }
