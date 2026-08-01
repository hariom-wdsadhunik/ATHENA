"""Research domain models for ATHENA v2.

Defines immutable Pydantic models for Features, Signals, Hypotheses, Experiments, Metrics,
ValidationResults, and Reports.
"""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from athena.core.types import FeatureName, Symbol


class Feature(BaseModel):
    """Immutable quantitative feature metadata domain model."""

    model_config = ConfigDict(frozen=True)

    name: FeatureName = Field(..., description="Unique feature identifier.")
    category: str = Field(..., description="Feature category (e.g., 'volatility', 'momentum').")
    lookback_window: int = Field(..., gt=0, description="Required lookback bars window.")
    is_stationary: bool = Field(default=False, description="Whether series passed stationarity test.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize feature metadata to dictionary."""
        return self.model_dump(mode="json")


class Signal(BaseModel):
    """Immutable alpha signal target allocation domain model."""

    model_config = ConfigDict(frozen=True)

    timestamp: datetime = Field(..., description="Signal generation timestamp (UTC).")
    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    weight: float = Field(..., ge=-1.0, le=1.0, description="Target portfolio weight allocation in [-1.0, 1.0].")

    def to_dict(self) -> dict[str, Any]:
        """Serialize signal payload to dictionary."""
        return self.model_dump(mode="json")


class Hypothesis(BaseModel):
    """Immutable scientific hypothesis specification domain model."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(..., description="Unique hypothesis identifier.")
    null_hypothesis: str = Field(..., description="Formal mathematical statement of Null Hypothesis (H0).")
    alternative_hypothesis: str = Field(..., description="Formal statement of Alternative Hypothesis (H1).")
    target_assets: list[Symbol] = Field(..., min_length=1, description="Target asset ticker symbols.")
    pre_registered_trials: int = Field(default=1, gt=0, description="Pre-registered parameter search trial count (N).")

    def to_dict(self) -> dict[str, Any]:
        """Serialize hypothesis to dictionary."""
        return self.model_dump(mode="json")


class Metric(BaseModel):
    """Immutable quantitative performance metric key-value pair."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Metric name (e.g., 'sharpe_ratio', 'max_drawdown').")
    value: float = Field(..., description="Numerical metric value.")
    unit: str = Field(default="", description="Optional metric unit (e.g., '%', 'ratio').")

    def to_dict(self) -> dict[str, Any]:
        """Serialize metric to dictionary."""
        return self.model_dump(mode="json")


class ValidationResult(BaseModel):
    """Immutable statistical hypothesis validation report domain model."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str = Field(..., description="Associated experiment identifier.")
    probabilistic_sharpe_ratio: float = Field(..., ge=0.0, le=1.0, description="PSR score in [0.0, 1.0].")
    deflated_sharpe_ratio: float = Field(..., ge=0.0, le=1.0, description="DSR score in [0.0, 1.0].")
    p_value: float = Field(..., ge=0.0, le=1.0, description="Adjusted statistical significance p-value.")
    is_statistically_significant: bool = Field(..., description="Whether DSR > 0.95 threshold gate passed.")
    metrics: list[Metric] = Field(default_factory=list, description="Performance metrics list.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation result to dictionary."""
        return self.model_dump(mode="json")


class Experiment(BaseModel):
    """Immutable research experiment run specification domain model."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str = Field(..., description="Unique experiment identifier.")
    title: str = Field(..., description="Descriptive experiment title.")
    researcher: str = Field(..., description="Quantitative researcher name.")
    hypothesis: Hypothesis = Field(..., description="Formal research hypothesis.")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), description="Creation UTC timestamp.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize experiment to dictionary."""
        return self.model_dump(mode="json")


class Report(BaseModel):
    """Immutable generated research diagnostic report container model."""

    model_config = ConfigDict(frozen=True)

    report_id: str = Field(..., description="Unique report identifier.")
    experiment_id: str = Field(..., description="Associated experiment identifier.")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), description="Generation UTC timestamp.")
    validation_result: ValidationResult = Field(..., description="Statistical validation result.")
    sha256_hash: str = Field(..., description="SHA-256 integrity hash of report artifact.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize report container to dictionary."""
        return self.model_dump(mode="json")


class ExperimentResult(BaseModel):
    """Immutable comprehensive research experiment execution result container."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str = Field(..., description="Unique experiment identifier.")
    configuration: dict[str, Any] = Field(..., description="Complete experiment configuration dictionary.")
    dataset_metadata: dict[str, Any] = Field(..., description="Dataset metadata details.")
    feature_metadata: dict[str, Any] = Field(..., description="Feature engineering metadata.")
    validation_summary: dict[str, Any] = Field(..., description="Validation engine output summary.")
    simulation_summary: dict[str, Any] = Field(..., description="Simulation engine output summary.")
    performance_metrics: dict[str, Any] = Field(..., description="Key quantitative performance metrics.")
    execution_time: float = Field(..., ge=0.0, description="Total execution runtime in seconds.")
    artifact_locations: dict[str, str] = Field(default_factory=dict, description="Artifact names/types to file paths mapping.")
    sha256_hashes: dict[str, str] = Field(default_factory=dict, description="Artifact paths to SHA256 checksums mapping.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize experiment result to dictionary."""
        return self.model_dump(mode="json")

