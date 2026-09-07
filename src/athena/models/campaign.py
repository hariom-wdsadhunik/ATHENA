"""Pydantic domain models for ATHENA Campaign Management System."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CampaignStatus(StrEnum):
    """Execution lifecycle status states for a quantitative research campaign."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class Campaign(BaseModel):
    """Immutable research campaign top-level domain model."""

    model_config = ConfigDict(frozen=True)

    campaign_id: str = Field(..., description="Unique campaign identifier (e.g. CMP_0001)")
    name: str = Field(..., description="Human-readable campaign title")
    description: str = Field("", description="Detailed research campaign objective")
    dataset_id: str = Field("DS_000001", description="Target market dataset ID")
    research_question: str = Field(..., description="Primary research question")
    strategy_name: str = Field(..., description="Target quantitative strategy name")
    status: CampaignStatus = Field(CampaignStatus.QUEUED, description="Current campaign status")
    created_at: str = Field(..., description="ISO-8601 UTC creation timestamp")
    started_at: str | None = Field(None, description="ISO-8601 UTC start timestamp")
    finished_at: str | None = Field(None, description="ISO-8601 UTC completion timestamp")
    total_experiments: int = Field(10, description="Total experiments planned in campaign")
    completed_experiments: int = Field(0, description="Count of successfully executed experiments")
    running_experiments: int = Field(0, description="Count of currently active experiments")
    failed_experiments: int = Field(0, description="Count of failed experiments")
    best_experiment_id: str | None = Field(None, description="Experiment ID with highest Sharpe ratio")
    best_sharpe: float | None = Field(None, description="Highest Sharpe ratio achieved in campaign")
    average_dsr: float | None = Field(None, description="Average Deflated Sharpe Ratio across experiments")
    average_sharpe: float | None = Field(None, description="Average Sharpe Ratio across experiments")
    notes: str = Field("", description="Researcher notes and annotations")
    tags: list[str] = Field(default_factory=list, description="Categorical tags")
    proposal_id: str | None = Field(None, description="Grounding proposal ID if dispatched from proposal")
    approval_request_id: str | None = Field(None, description="Grounding approval request ID if dispatched from proposal")

    def to_dict(self) -> dict[str, Any]:
        """Convert campaign model to dictionary."""
        return self.model_dump()


class CampaignSummary(BaseModel):
    """Statistical summary container for a research campaign."""

    model_config = ConfigDict(frozen=True)

    campaign_id: str = Field(..., description="Campaign ID")
    total_experiments: int = Field(..., description="Total planned experiments")
    completed_experiments: int = Field(..., description="Completed experiments")
    throughput_per_minute: float = Field(0.0, description="Execution throughput in experiments per minute")
    estimated_completion_seconds: float = Field(0.0, description="Estimated time remaining in seconds")
    average_sharpe: float | None = Field(None, description="Average Sharpe ratio")
    average_dsr: float | None = Field(None, description="Average DSR score")
    best_sharpe: float | None = Field(None, description="Best Sharpe ratio")
    success_rate: float = Field(100.0, description="Percentage of non-failed experiments")

    def to_dict(self) -> dict[str, Any]:
        """Convert summary model to dictionary."""
        return self.model_dump()
