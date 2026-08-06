"""FastAPI REST routes for Research Workspace in ATHENA Workspace."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from athena.datasets.service import DatasetService
from athena.research.execution import research_execution_engine
from athena.strategy.signals import STRATEGY_REGISTRY

router = APIRouter(prefix="/api/v1/research", tags=["research"])
dataset_service = DatasetService()


class ResearchParameterSpec(BaseModel):
    """Specification for a single strategy parameter range."""

    name: str = Field(..., description="Parameter name")
    type: str = Field("float", description="Parameter type: integer, float, boolean, categorical")
    min_val: float | None = Field(None, description="Minimum numeric value")
    max_val: float | None = Field(None, description="Maximum numeric value")
    step: float | None = Field(None, description="Step increment")
    options: list[str] | None = Field(None, description="Categorical options")
    default: Any = Field(None, description="Default value")


class ResearchValidationRequest(BaseModel):
    """Payload for validating a research workspace experiment configuration."""

    question: str = Field(..., min_length=1, description="Research question or hypothesis text.")
    dataset_id: str = Field(..., description="Target dataset ID (e.g. DS_000001).")
    strategy_name: str = Field(..., description="Selected strategy name.")
    validation_methods: list[str] = Field(default_factory=list, description="Enabled validation methods.")
    max_experiments: int = Field(100, ge=1, le=10000, description="Experiment budget cap.")
    max_runtime_seconds: int = Field(3600, ge=10, description="Max runtime limit in seconds.")
    random_seed: int = Field(42, description="Deterministic random seed.")
    priority: str = Field("NORMAL", description="Priority level: LOW, NORMAL, HIGH, CRITICAL.")
    parameters: list[ResearchParameterSpec] = Field(default_factory=list, description="Parameter ranges.")


class ResearchValidationResponse(BaseModel):
    """Validation response for research workspace configuration."""

    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    estimated_combinations: int = 1
    summary: str = ""


@router.get("/strategies", response_model=list[dict[str, Any]])
def list_available_strategies() -> list[dict[str, Any]]:
    """List all available quantitative strategies from the Strategy Registry."""
    strategies: list[dict[str, Any]] = []

    # Get registered strategies
    registered_names = STRATEGY_REGISTRY.list_registered()

    # Pre-defined metadata for known strategies
    meta_map: dict[str, dict[str, Any]] = {
        "MeanReversionStrategy": {
            "description": "Mean-reversion alpha strategy using rolling Z-score feature thresholds.",
            "default_params": [
                {"name": "zscore_col", "type": "categorical", "options": ["zscore_20", "zscore_50"], "default": "zscore_20"},
                {"name": "entry_threshold", "type": "float", "min_val": 1.0, "max_val": 3.5, "step": 0.25, "default": 2.0},
            ],
        },
        "TrendFollowingStrategy": {
            "description": "Trend-following alpha strategy using fractionally differenced or trend feature direction.",
            "default_params": [
                {"name": "feature_col", "type": "categorical", "options": ["frac_diff_0.4", "rsi_14", "ema_cross"], "default": "frac_diff_0.4"},
            ],
        },
    }

    for name in registered_names:
        meta = meta_map.get(
            name,
            {
                "description": f"Quantitative signal strategy: {name}",
                "default_params": [],
            },
        )
        strategies.append(
            {
                "name": name,
                "description": meta["description"],
                "parameters": meta["default_params"],
            }
        )

    # Fallback if registry empty in test context
    if not strategies:
        strategies = [
            {
                "name": "MeanReversionStrategy",
                "description": "Mean-reversion alpha strategy using rolling Z-score feature thresholds.",
                "parameters": [
                    {"name": "zscore_col", "type": "categorical", "options": ["zscore_20", "zscore_50"], "default": "zscore_20"},
                    {"name": "entry_threshold", "type": "float", "min_val": 1.0, "max_val": 3.5, "step": 0.25, "default": 2.0},
                ],
            },
            {
                "name": "TrendFollowingStrategy",
                "description": "Trend-following alpha strategy using fractionally differenced or trend feature direction.",
                "parameters": [
                    {"name": "feature_col", "type": "categorical", "options": ["frac_diff_0.4", "rsi_14"], "default": "frac_diff_0.4"},
                ],
            },
        ]

    return strategies


@router.post("/validate", response_model=ResearchValidationResponse)
def validate_research_configuration(req: ResearchValidationRequest) -> ResearchValidationResponse:
    """Validate a research configuration payload before starting execution."""
    errors: list[str] = []
    warnings: list[str] = []

    # Check dataset existence
    ds_meta = dataset_service.get_dataset(req.dataset_id)
    if not ds_meta:
        warnings.append(f"Target dataset '{req.dataset_id}' not found in registry.")

    # Validate research question length
    if len(req.question.strip()) < 5:
        errors.append("Research question must be at least 5 characters long.")

    # Check strategy registered
    registered_names = STRATEGY_REGISTRY.list_registered()
    if registered_names and req.strategy_name not in registered_names:
        warnings.append(f"Strategy '{req.strategy_name}' is not registered in core STRATEGY_REGISTRY.")

    # Check validation methods
    if not req.validation_methods:
        warnings.append("No statistical validation methods selected. Results may be vulnerable to overfitting.")

    # Estimate parameter combination count
    combinations = 1
    for p in req.parameters:
        if p.type in ("integer", "float") and p.min_val is not None and p.max_val is not None and p.step and p.step > 0:
            count = max(1, int((p.max_val - p.min_val) / p.step) + 1)
            combinations *= count
        elif p.type == "categorical" and p.options:
            combinations *= max(1, len(p.options))

    if combinations > req.max_experiments:
        warnings.append(f"Parameter grid produces {combinations} combinations, which exceeds the max budget of {req.max_experiments}.")

    ds_symbol = ds_meta.symbol if ds_meta else req.dataset_id
    val_str = " + ".join(req.validation_methods) if req.validation_methods else "None"
    summary = f"Dataset: {ds_symbol} | Strategy: {req.strategy_name} | Validation: {val_str} | Budget: {req.max_experiments} Experiments"

    return ResearchValidationResponse(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        estimated_combinations=combinations,
        summary=summary,
    )

@router.post("/submit", response_model=dict[str, Any])
def submit_research_job(req: ResearchValidationRequest) -> dict[str, Any]:
    """Submit a research workspace job for real execution."""
    val_res = validate_research_configuration(req)
    if not val_res.valid:
        raise HTTPException(status_code=400, detail=" | ".join(val_res.errors))

    job = research_execution_engine.submit_job(req.model_dump())
    return {
        "status": job.status.value,
        "job_id": job.job_id,
        "summary": val_res.summary,
        "estimated_combinations": val_res.estimated_combinations,
        "message": f"Research job '{job.job_id}' successfully queued for execution.",
    }


@router.get("/jobs", response_model=list[dict[str, Any]])
def list_research_jobs() -> list[dict[str, Any]]:
    """List all research jobs."""
    jobs = research_execution_engine.list_jobs()
    return [j.to_dict() for j in jobs]


@router.get("/jobs/{job_id}", response_model=dict[str, Any])
def get_research_job_detail(job_id: str) -> dict[str, Any]:
    """Get detailed state and progress of a research job."""
    job = research_execution_engine.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Research job '{job_id}' not found.")
    return job.to_dict()


@router.post("/jobs/{job_id}/cancel", response_model=dict[str, Any])
def cancel_research_job(job_id: str) -> dict[str, Any]:
    """Cancel an active research job."""
    success = research_execution_engine.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail=f"Job '{job_id}' cannot be cancelled or was not found.")
    return {"status": "cancelled", "job_id": job_id, "message": f"Research job '{job_id}' cancelled."}
