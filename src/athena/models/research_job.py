"""Pydantic domain models for ATHENA Research Job Execution System."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResearchJobStatus(StrEnum):
    """Execution status lifecycle states for a quantitative research job."""

    QUEUED = "QUEUED"
    VALIDATING = "VALIDATING"
    GENERATING = "GENERATING"
    RUNNING = "RUNNING"
    ANALYZING = "ANALYZING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ResearchJobProgress(BaseModel):
    """Live execution progress metrics for an active research job."""

    model_config = ConfigDict(frozen=True)

    current_stage: str = "QUEUED"
    current_experiment: int = 0
    completed_experiments: int = 0
    total_experiments: int = 1
    elapsed_seconds: float = 0.0
    estimated_seconds_remaining: float = 0.0
    latest_result: dict[str, Any] | None = None
    latest_discovery: str | None = None
    error_message: str | None = None


class ResearchJob(BaseModel):
    """Immutable research job execution record."""

    model_config = ConfigDict(frozen=True)

    job_id: str = Field(..., description="Unique job identifier (e.g. JOB_0042)")
    campaign_id: str | None = Field(default=None, description="Optional parent campaign ID")
    question: str = Field(..., description="Research question or hypothesis text")
    dataset_id: str = Field(..., description="Target dataset ID")
    strategy_name: str = Field(..., description="Target strategy name")
    validation_methods: list[str] = Field(default_factory=list, description="Enabled validation pipeline methods")
    max_experiments: int = Field(100, description="Max experiment budget cap")
    max_runtime_seconds: int = Field(3600, description="Max runtime limit in seconds")
    random_seed: int = Field(42, description="Deterministic random seed")
    priority: str = Field("NORMAL", description="Job priority level")
    parameters: list[dict[str, Any]] = Field(default_factory=list, description="Parameter range specifications")
    status: ResearchJobStatus = Field(ResearchJobStatus.QUEUED, description="Current job status")
    progress: ResearchJobProgress = Field(default_factory=ResearchJobProgress, description="Live job progress container")
    created_at: str = Field(..., description="ISO-8601 UTC timestamp of job creation")
    updated_at: str = Field(..., description="ISO-8601 UTC timestamp of last status update")

    def to_dict(self) -> dict[str, Any]:
        """Convert job model to dictionary."""
        return self.model_dump()
