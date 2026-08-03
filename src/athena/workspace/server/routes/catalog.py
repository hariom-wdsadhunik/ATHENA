"""Catalog, Search, Compare, and Pareto REST endpoints for ATHENA Workspace (ENG-16)."""

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from athena.catalog.comparison import ExperimentComparisonEngine
from athena.catalog.models import ExperimentRecord
from athena.workspace.server.dependencies import get_workspace_context

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


class CompareRequest(BaseModel):
    """Payload for side-by-side experiment comparison."""

    experiment_ids: list[str] = Field(..., min_length=1, description="List of experiment IDs to compare.")


@router.get("/records")
def get_catalog_records(
    symbol: str | None = None,
    strategy_name: str | None = None,
    validation_method: str | None = None,
    min_sharpe: float | None = None,
    query: str | None = None,
    sort_by: str | None = "sharpe_ratio",
    ascending: bool = False,
    limit: int = 500,
) -> dict[str, Any]:
    """Retrieve catalog records filtered, searched, and sorted."""
    ctx = get_workspace_context()

    records = ctx.catalog.filter(
        symbol=symbol,
        strategy_name=strategy_name,
        validation_method=validation_method,
        min_sharpe=min_sharpe,
    )

    if query:
        # Check regex or fallback text search
        try:
            pattern = re.compile(query, re.IGNORECASE)
            records = [
                r for r in records
                if pattern.search(r.experiment_id)
                or pattern.search(r.strategy_name)
                or pattern.search(r.symbol)
                or any(pattern.search(tag) for tag in r.tags)
            ]
        except re.error:
            q_lower = query.lower()
            records = [
                r for r in records
                if q_lower in r.experiment_id.lower()
                or q_lower in r.strategy_name.lower()
                or q_lower in r.symbol.lower()
            ]

    if sort_by:
        records = ctx.catalog.sort(records=records, by=sort_by, ascending=ascending)

    records = records[:limit]

    return {
        "count": len(records),
        "records": [r.model_dump() for r in records],
    }


@router.get("/records/{experiment_id}")
def get_experiment_record(experiment_id: str) -> dict[str, Any]:
    """Fetch single experiment record by ID."""
    ctx = get_workspace_context()
    record = ctx.catalog.get(experiment_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found in catalog.")
    return dict(record.model_dump())


@router.post("/compare")
def compare_experiments(body: CompareRequest) -> dict[str, Any]:
    """Compare multiple experiments side-by-side."""
    ctx = get_workspace_context()
    records: list[ExperimentRecord] = []
    for exp_id in body.experiment_ids:
        r = ctx.catalog.get(exp_id)
        if r:
            records.append(r)

    if not records:
        raise HTTPException(status_code=404, detail="No matching experiments found to compare.")

    comp_engine = ExperimentComparisonEngine()
    matrix = comp_engine.compare(records)
    return dict(matrix.model_dump())


@router.get("/pareto")
def get_pareto_frontier(
    metric_x: str = "max_drawdown",
    metric_y: str = "sharpe_ratio",
    top_n: int = 20,
) -> dict[str, Any]:
    """Calculate Pareto frontier points across specified metrics."""
    ctx = get_workspace_context()
    all_records = ctx.registry.list_records()
    if not all_records:
        return {
            "metric_x": metric_x,
            "metric_y": metric_y,
            "pareto_count": 0,
            "total_count": 0,
            "pareto_records": [],
            "scatter_points": [],
        }

    ranking_res = ctx.ranking_engine.rank(experiments=all_records)
    pareto_ids = set(ranking_res.pareto_efficient_ids)

    pareto_recs = [r for r in all_records if r.experiment_id in pareto_ids]

    return {
        "metric_x": metric_x,
        "metric_y": metric_y,
        "pareto_count": len(pareto_recs),
        "total_count": len(all_records),
        "pareto_records": [r.model_dump() for r in pareto_recs[:top_n]],
        "scatter_points": [
            {
                "experiment_id": r.experiment_id,
                "strategy_name": r.strategy_name,
                "x": r.metrics.get(metric_x, 0.0),
                "y": r.metrics.get(metric_y, 0.0),
                "is_pareto": r.experiment_id in pareto_ids,
            }
            for r in all_records
        ],
    }


@router.get("/duplicates")
def get_duplicate_experiments(threshold: float = 0.95) -> dict[str, Any]:
    """Detect duplicate or highly similar experiment configurations."""
    ctx = get_workspace_context()
    records = ctx.registry.list_records()
    matches = ctx.duplicate_engine.find_duplicates(experiments=records, similarity_threshold=threshold)
    return {
        "duplicate_count": len(matches),
        "pairs": [m.model_dump() for m in matches],
    }


@router.get("/timeline")
def get_research_timeline() -> dict[str, Any]:
    """Return chronological timeline of experiments."""
    ctx = get_workspace_context()
    records = ctx.registry.list_records()
    sorted_records = sorted(records, key=lambda r: r.timestamp_utc)
    return {
        "timeline": [
            {
                "experiment_id": r.experiment_id,
                "timestamp": r.timestamp_utc,
                "strategy_name": r.strategy_name,
                "symbol": r.symbol,
                "sharpe_ratio": r.metrics.get("sharpe_ratio", 0.0),
                "total_return": r.metrics.get("total_return", 0.0),
                "max_drawdown": r.metrics.get("max_drawdown", 0.0),
            }
            for r in sorted_records
        ],
    }
