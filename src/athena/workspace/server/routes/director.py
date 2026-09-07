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


@router.get("/proposals/pending", response_model=list[dict[str, Any]])
def list_pending_proposal_requests() -> list[dict[str, Any]]:
    """Fetch list of all pending ProposalApprovalRequest objects."""
    director = _get_director()
    pending = director.approval_gate.list_pending_proposals()
    return [req.model_dump() for req in pending]


@router.post("/proposals/approve", response_model=dict[str, Any])
def approve_proposal_request(
    proposal_id: str = Body(..., embed=True),
    approver_id: str | None = Body(None, embed=True),
) -> dict[str, Any]:
    """Submit human sign-off for a pending ValidatedResearchProposal request."""
    director = _get_director()
    from athena.director.approval.human_gate import ApprovalGateError

    try:
        req = director.approval_gate.approve_proposal(proposal_id, approver_id=approver_id)
        res: dict[str, Any] = req.model_dump()
        return res
    except ApprovalGateError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err


@router.post("/proposals/reject", response_model=dict[str, Any])
def reject_proposal_request(
    proposal_id: str = Body(..., embed=True),
    reason: str = Body(..., embed=True),
    approver_id: str | None = Body(None, embed=True),
) -> dict[str, Any]:
    """Submit human rejection for a pending ValidatedResearchProposal request."""
    director = _get_director()
    from athena.director.approval.human_gate import ApprovalGateError

    try:
        req = director.approval_gate.reject_proposal(proposal_id, reason=reason, approver_id=approver_id)
        res: dict[str, Any] = req.model_dump()
        return res
    except ApprovalGateError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err


@router.post("/proposals/cancel", response_model=dict[str, Any])
def cancel_proposal_request(
    proposal_id: str = Body(..., embed=True),
    reason: str = Body("Cancelled via API", embed=True),
) -> dict[str, Any]:
    """Submit cancellation for a pending ValidatedResearchProposal request."""
    director = _get_director()
    from athena.director.approval.human_gate import ApprovalGateError

    try:
        req = director.approval_gate.cancel_proposal(proposal_id, reason=reason)
        res: dict[str, Any] = req.model_dump()
        return res
    except ApprovalGateError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err


@router.post("/proposals/dispatch", response_model=dict[str, Any])
def dispatch_approved_proposal_request(
    proposal_id: str = Body(..., embed=True),
) -> dict[str, Any]:
    """Dispatch an approved ValidatedResearchProposal request to a research campaign."""
    director = _get_director()
    from athena.director.bridge.campaign_dispatcher import DispatcherBridgeError

    try:
        camp = director.dispatch_approved_proposal(proposal_id)
        res: dict[str, Any] = camp.to_dict()
        return res
    except DispatcherBridgeError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err

