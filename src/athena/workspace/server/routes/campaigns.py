"""FastAPI REST routes for Campaign Management in ATHENA Workspace."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from athena.campaign.models import CampaignRecord
from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/campaigns", tags=["campaigns"])


def _get_campaigns_dir() -> Path:
    ctx = get_workspace_context()
    path = ctx.root_dir / "artifacts" / "campaigns"
    path.mkdir(parents=True, exist_ok=True)
    return path


@router.get("", response_model=list[dict[str, Any]])
def list_campaigns() -> list[dict[str, Any]]:
    """List all registered research campaigns."""
    path = _get_campaigns_dir()

    campaigns: list[dict[str, Any]] = []
    for item in path.iterdir():
        if item.is_dir():
            spec_file = item / "spec.json"
            if spec_file.exists():
                with open(spec_file, encoding="utf-8") as f:
                    rec = CampaignRecord.model_validate_json(f.read())
                    campaigns.append(
                        {
                            "campaign_id": rec.campaign_id,
                            "name": rec.name,
                            "state": rec.state,
                            "created_at": rec.created_at,
                            "updated_at": rec.updated_at,
                            "hypotheses_count": len(rec.hypotheses),
                            "completed_trials_count": len(rec.completed_trials),
                        }
                    )
    return campaigns


@router.get("/{campaign_id}", response_model=dict[str, Any])
def get_campaign_detail(campaign_id: str) -> dict[str, Any]:
    """Get detailed state record for a research campaign."""
    spec_path = _get_campaigns_dir() / campaign_id / "spec.json"
    if not spec_path.exists():
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    with open(spec_path, encoding="utf-8") as f:
        rec = CampaignRecord.model_validate_json(f.read())
    return rec.model_dump()


@router.get("/{campaign_id}/dag", response_model=dict[str, Any])
def get_campaign_dag(campaign_id: str) -> dict[str, Any]:
    """Get DAG graph structure of campaign hypotheses and dependencies."""
    spec_path = _get_campaigns_dir() / campaign_id / "spec.json"
    if not spec_path.exists():
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    with open(spec_path, encoding="utf-8") as f:
        rec = CampaignRecord.model_validate_json(f.read())

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for h in rec.hypotheses:
        nodes.append(
            {
                "id": h.hypothesis_id,
                "label": f"{h.hypothesis_id}: {h.description[:30]}...",
                "status": h.status,
                "posterior": h.current_posterior,
            }
        )
        for child_id in h.dependent_hypothesis_ids:
            edges.append({"source": h.hypothesis_id, "target": child_id})

    return {"nodes": nodes, "edges": edges}


@router.get("/{campaign_id}/evidence", response_model=dict[str, float])
def get_campaign_evidence(campaign_id: str) -> dict[str, float]:
    """Get current Bayesian conviction summary for campaign hypotheses."""
    spec_path = _get_campaigns_dir() / campaign_id / "spec.json"
    if not spec_path.exists():
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    with open(spec_path, encoding="utf-8") as f:
        rec = CampaignRecord.model_validate_json(f.read())

    return rec.bayes_conviction_summary
