"""FastAPI REST routes for Autonomous Research Director in ATHENA Workspace (ENG-20).

Endpoints:
  GET  /api/v1/director/status                — Fetch Director FSM state and budget usage
  POST /api/v1/director/monitor               — Trigger cross-engine system audit and cycle
  GET  /api/v1/director/roadmap              — Fetch active weekly research roadmap
  POST /api/v1/director/approve              — Submit human approval sign-off token
  POST /api/v1/director/pause/{campaign_id}  — Pause running campaign
  POST /api/v1/director/resume/{campaign_id} — Resume paused campaign
"""

from typing import Any

from fastapi import APIRouter, Body, HTTPException, Path

from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/director", tags=["director"])


def _get_director() -> Any:
    ctx = get_workspace_context()
    return ctx.get_director()


@router.get("/status", response_model=dict[str, Any])
def get_director_status() -> dict[str, Any]:
    """Fetch current Director state machine and compute budget status."""
    director = _get_director()
    record = director.get_status_record()
    res: dict[str, Any] = record.model_dump()
    return res


@router.post("/monitor", response_model=dict[str, Any])
def trigger_director_cycle(
    candidate_specs: list[dict[str, Any]] | None = Body(None),
) -> dict[str, Any]:
    """Trigger a Director lifecycle cycle and objective prioritization."""
    director = _get_director()
    record = director.run_lifecycle_cycle(candidate_objective_specs=candidate_specs)
    res: dict[str, Any] = record.model_dump()
    return res


@router.get("/roadmap", response_model=dict[str, Any])
def get_research_roadmap() -> dict[str, Any]:
    """Fetch active weekly research roadmap."""
    director = _get_director()
    roadmap = director.get_roadmap()
    if roadmap is None:
        return {"message": "No active research roadmap generated. Call POST /api/v1/director/monitor."}
    res: dict[str, Any] = roadmap.model_dump()
    return res


@router.post("/approve", response_model=dict[str, Any])
def submit_human_approval(token: str = Body(..., embed=True)) -> dict[str, Any]:
    """Submit human sign-off for a pending approval token."""
    director = _get_director()
    success = director.approve_token(token)
    if not success:
        raise HTTPException(
            status_code=400,
            detail=f"Approval token '{token}' not found or already processed.",
        )
    return {"token": token, "status": "APPROVED", "message": "Human sign-off accepted."}


@router.post("/pause/{campaign_id}", response_model=dict[str, Any])
def pause_campaign(
    campaign_id: str = Path(..., description="Unique campaign ID to pause"),
    reason: str = Body("Manual pause via API", embed=True),
) -> dict[str, Any]:
    """Pause a running campaign."""
    director = _get_director()
    success = director.scheduler.pause_campaign(campaign_id, reason=reason)
    if not success:
        raise HTTPException(status_code=404, detail=f"Campaign '{campaign_id}' not active.")
    return {"campaign_id": campaign_id, "status": "PAUSED", "reason": reason}


@router.post("/resume/{campaign_id}", response_model=dict[str, Any])
def resume_campaign(
    campaign_id: str = Path(..., description="Unique campaign ID to resume"),
) -> dict[str, Any]:
    """Resume a paused campaign."""
    director = _get_director()
    success = director.scheduler.resume_campaign(campaign_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Campaign '{campaign_id}' not paused.")
    return {"campaign_id": campaign_id, "status": "RUNNING"}
