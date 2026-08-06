"""FastAPI REST routes for AI Research Scientist in ATHENA Workspace (ENG-19).

Endpoints:
  POST /api/v1/scientist/ask          — Submit research query and receive zero-hallucination answer
  GET  /api/v1/scientist/propose      — Fetch evidence-grounded experiment proposals
  GET  /api/v1/scientist/contradictions — Fetch root-cause contradiction analyses
  POST /api/v1/scientist/plan         — Generate Bayesian campaign research plan
"""

from typing import Any

from fastapi import APIRouter, Body, Query

from athena.scientist.integration.workspace_adapter import WorkspaceScientistAdapter
from athena.scientist.models import ScientistQuery
from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/scientist", tags=["scientist"])


def _get_scientist_engine() -> Any:
    ctx = get_workspace_context()
    adapter = WorkspaceScientistAdapter(root_dir=ctx.root_dir)
    return adapter.get_engine()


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
