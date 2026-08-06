"""Data schemas for Autonomous Research Director (ENG-20).

Level 10 / 10.5 architecture models governing research lifecycle state transitions,
compute budgeting, EVR objective prioritization, roadmap generation, and approval gates.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ComputeBudget(BaseModel):
    """Resource constraints for quantitative research execution."""

    max_trials: int = Field(default=50, ge=1)
    max_execution_seconds: float = Field(default=3600.0, ge=10.0)
    max_parallel_threads: int = Field(default=4, ge=1, le=32)
    allocated_trials: int = 0
    allocated_seconds: float = 0.0


class ResearchObjective(BaseModel):
    """Prioritized quantitative research objective."""

    objective_id: str
    title: str
    target_strategy: str
    target_symbol: str
    target_timeframe: str
    evr_score: float
    information_gain_bits: float
    confidence_gap: float
    estimated_cost_trials: int = 1
    status: Literal["PENDING", "APPROVED", "RUNNING", "PAUSED", "COMPLETED", "REJECTED"] = "PENDING"


class ResearchRoadmap(BaseModel):
    """Weekly quantitative research roadmap output."""

    roadmap_id: str
    generated_at_utc: str
    period_start: str
    period_end: str
    compute_budget: ComputeBudget
    prioritized_objectives: list[ResearchObjective] = Field(default_factory=list)
    competing_hypotheses_summary: list[dict[str, Any]] = Field(default_factory=list)
    active_campaign_ids: list[str] = Field(default_factory=list)
    paused_campaign_ids: list[str] = Field(default_factory=list)
    human_approval_required: bool = True
    approval_status: Literal["PENDING", "APPROVED", "REJECTED"] = "PENDING"


class DirectorStateRecord(BaseModel):
    """Snapshot of Director state machine and metrics."""

    current_state: str
    active_objectives_count: int
    active_campaigns_count: int
    paused_campaigns_count: int
    budget_usage_percent: float
    last_roadmap_id: str | None = None
    pending_approvals_count: int = 0
