"""FastAPI REST routes for AI Research Scientist in ATHENA Workspace (ENG-19 / ENG-29 / Task 21.8).

Endpoints:
  GET  /api/v1/scientist/settings       — Fetch safe operational settings and API key readiness
  POST /api/v1/scientist/evidence       — Build bounded evidence grounding bundle for a research query
  POST /api/v1/scientist/reason         — Execute full grounded reasoning, citation validation & proposal flow
  POST /api/v1/scientist/ask            — Submit research query and receive zero-hallucination answer
  GET  /api/v1/scientist/propose        — Fetch evidence-grounded experiment proposals
  GET  /api/v1/scientist/contradictions — Fetch root-cause contradiction analyses
  POST /api/v1/scientist/plan           — Generate Bayesian campaign research plan
"""

from typing import Any, cast

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel, Field

from athena.scientist.integration.workspace_adapter import WorkspaceScientistAdapter
from athena.scientist.models import ScientistQuery
from athena.scientist.service import ScientistWorkspaceService
from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/scientist", tags=["scientist"])


class ScientistEvidenceRequest(BaseModel):
    """Payload for building an evidence grounding bundle."""

    question: str = Field(..., min_length=1, description="Research question or hypothesis text.")
    strategy_names: list[str] | None = Field(None, description="Optional target strategy names.")
    feature_names: list[str] | None = Field(None, description="Optional target feature names.")
    symbol: str | None = Field(None, description="Optional target symbol filter.")
    timeframe: str | None = Field(None, description="Optional target timeframe filter.")
    dataset_id: str | None = Field(None, description="Optional target dataset ID.")


class ScientistReasoningRequest(BaseModel):
    """Payload for end-to-end grounded reasoning execution."""

    question: str = Field(..., min_length=1, description="Research question or hypothesis text.")
    strategy_names: list[str] | None = Field(None, description="Optional target strategy names.")
    feature_names: list[str] | None = Field(None, description="Optional target feature names.")
    symbol: str | None = Field(None, description="Optional target symbol filter.")
    timeframe: str | None = Field(None, description="Optional target timeframe filter.")
    dataset_id: str | None = Field(None, description="Optional target dataset ID.")
    submit_for_approval: bool = Field(True, description="Whether to submit valid proposal to HumanApprovalGate.")


def _get_scientist_service() -> ScientistWorkspaceService:
    ctx = get_workspace_context()
    return cast(ScientistWorkspaceService, ctx.get_scientist_service())


def _get_scientist_engine() -> Any:
    ctx = get_workspace_context()
    adapter = WorkspaceScientistAdapter(root_dir=ctx.root_dir)
    return adapter.get_engine()


@router.get("/settings", response_model=dict[str, Any])
def get_scientist_settings() -> dict[str, Any]:
    """Fetch safe operational settings and API key readiness.

    SECURITY GUARANTEE:
    NVIDIA_API_KEY is NEVER exposed or returned by this or any other endpoint.
    """
    service = _get_scientist_service()
    return service.get_settings()


@router.post("/evidence", response_model=dict[str, Any])
def build_evidence_bundle(req: ScientistEvidenceRequest) -> dict[str, Any]:
    """Build a bounded evidence grounding bundle for a research query."""
    service = _get_scientist_service()
    bundle = service.build_evidence(
        question=req.question,
        strategy_names=req.strategy_names,
        feature_names=req.feature_names,
        symbol=req.symbol,
        timeframe=req.timeframe,
    )
    return bundle.model_dump()


@router.post("/reason", response_model=dict[str, Any])
def execute_grounded_reasoning(req: ScientistReasoningRequest) -> dict[str, Any]:
    """Execute end-to-end grounded reasoning: Question -> Evidence -> Provider/Fallback -> Citation Validation -> Proposal -> Approval Request."""
    service = _get_scientist_service()
    return service.execute_full_pipeline(
        question=req.question,
        strategy_names=req.strategy_names,
        feature_names=req.feature_names,
        symbol=req.symbol,
        timeframe=req.timeframe,
        submit_for_approval=req.submit_for_approval,
    )


@router.post("/ask", response_model=dict[str, Any])
def ask_scientist(query: ScientistQuery) -> dict[str, Any]:
    """Submit a research question to the AI Research Scientist."""
    engine = _get_scientist_engine()
    answer = engine.ask(query)
    result: dict[str, Any] = answer.model_dump()
    return result


@router.get("/propose", response_model=list[dict[str, Any]])
def propose_experiments(
    limit: int = Query(5, ge=1, le=50, description="Maximum number of experiment proposals"),
) -> list[dict[str, Any]]:
    """Fetch top ranked zero-hallucination experiment proposals."""
    engine = _get_scientist_engine()
    proposals = engine.propose_experiments(limit=limit)
    return [p.model_dump() for p in proposals]


@router.get("/contradictions", response_model=list[dict[str, Any]])
def list_contradiction_analyses() -> list[dict[str, Any]]:
    """Fetch root-cause decomposition for active research contradictions."""
    engine = _get_scientist_engine()
    analyses = engine.analyze_contradictions()
    return [a.model_dump() for a in analyses]


@router.post("/plan", response_model=dict[str, Any])
def generate_research_plan(
    campaign_name: str = Body(..., embed=True),
    target_strategy: str = Body(..., embed=True),
    target_symbol: str = Body(..., embed=True),
    target_timeframe: str = Body(..., embed=True),
    parameter_space: dict[str, list[Any]] = Body(..., embed=True),
) -> dict[str, Any]:
    """Generate a Bayesian campaign research plan derived from Information Gain."""
    engine = _get_scientist_engine()
    plan = engine.create_research_plan(
        campaign_name=campaign_name,
        target_strategy=target_strategy,
        target_symbol=target_symbol,
        target_timeframe=target_timeframe,
        parameter_space=parameter_space,
    )
    result: dict[str, Any] = plan.model_dump()
    return result
