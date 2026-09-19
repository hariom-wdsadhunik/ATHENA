"""Domain models and Pydantic schemas for ATHENA Multi-Experiment Orchestrator (ENG-11)."""

from enum import StrEnum
from pathlib import Path
from typing import Any, Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from athena.config import ExperimentConfig
from athena.core.constants import DEFAULT_RANDOM_SEED
from athena.optimization.builder import SearchSpace
from athena.orchestration.exceptions import SweepGuardrailError

MAX_ORCHESTRATION_TRIALS: Final[int] = 500
ABSOLUTE_MAX_TRIALS: Final[int] = 2000
DEFAULT_CONSECUTIVE_FAILURE_LIMIT: Final[int] = 5
DEFAULT_MAX_FAILURE_RATE: Final[float] = 0.05
DEFAULT_MIN_TRIALS_FOR_FAILURE_RATE: Final[int] = 20
DEFAULT_PER_TRIAL_TIMEOUT_SECONDS: Final[float] = 60.0
DEFAULT_SWEEP_TIMEOUT_SECONDS: Final[float] = 7200.0


class TrialStatus(StrEnum):
    """Execution status for an individual candidate trial."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class SweepStatus(StrEnum):
    """Lifecycle status for a multi-experiment orchestration sweep."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    ABORTED = "ABORTED"


class SweepConfig(BaseModel):
    """Immutable specification for multi-experiment hyperparameter sweep."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    sweep_id: str = Field(..., description="Unique identifier for the sweep (e.g. SWP_20260919_001).")
    base_config: ExperimentConfig | dict[str, Any] | str | Path = Field(
        ..., description="Base experiment configuration or path to base YAML."
    )
    search_type: Literal["grid", "random"] = Field(
        default="grid", description="Search algorithm ('grid' or 'random')."
    )
    search_space: dict[str, Any] = Field(
        default_factory=dict, description="Parameter search space map compatible with SearchSpace."
    )
    n_trials: int = Field(
        default=10, ge=1, description="Number of random parameter combinations to draw (random search only)."
    )
    random_seed: int = Field(
        default=DEFAULT_RANDOM_SEED, description="Deterministic random seed for PRNG sampling."
    )
    metric_name: str = Field(
        default="sharpe_ratio", description="Target metric for selecting best nominal candidate."
    )
    mode: Literal["max", "min"] = Field(
        default="max", description="Direction of optimization ('max' or 'min')."
    )
    max_failure_rate: float = Field(
        default=DEFAULT_MAX_FAILURE_RATE, ge=0.0, le=1.0, description="Circuit breaker max failure rate."
    )
    consecutive_failure_limit: int = Field(
        default=DEFAULT_CONSECUTIVE_FAILURE_LIMIT, ge=1, description="Circuit breaker consecutive failure limit."
    )
    min_trials_for_failure_rate: int = Field(
        default=DEFAULT_MIN_TRIALS_FOR_FAILURE_RATE, ge=1, description="Minimum trials before checking failure rate."
    )
    per_trial_timeout_seconds: float = Field(
        default=DEFAULT_PER_TRIAL_TIMEOUT_SECONDS, gt=0.0, description="Per-trial execution timeout in seconds."
    )
    sweep_timeout_seconds: float = Field(
        default=DEFAULT_SWEEP_TIMEOUT_SECONDS, gt=0.0, description="Total sweep execution timeout in seconds."
    )
    allow_extended_trials: bool = Field(
        default=False, description="Explicit operator authorization to execute between 501 and 2000 trials."
    )
    is_autonomous: bool = Field(
        default=False, description="Flag indicating invocation by autonomous Director/Scientist loop."
    )
    operator_identity: str | None = Field(
        default=None, description="Operator or runtime identity authorizing the sweep."
    )
    tags: list[str] = Field(
        default_factory=list, description="Categorical or descriptive tags associated with sweep."
    )

    @model_validator(mode="after")
    def validate_guardrails_and_search_space(self) -> "SweepConfig":
        """Validate search space completeness and enforce fail-closed trial count guardrails."""
        if not self.search_space:
            raise SweepGuardrailError(
                f"Search space dictionary for sweep '{self.sweep_id}' cannot be empty.",
                context={"sweep_id": self.sweep_id},
            )

        # Parse with SearchSpace to calculate combination bounds
        space = SearchSpace(self.search_space)
        if self.search_type == "grid":
            planned_count = space.calculate_total_combinations()
        else:
            total_possible = space.calculate_total_combinations()
            planned_count = min(self.n_trials, total_possible)

        if planned_count > ABSOLUTE_MAX_TRIALS:
            raise SweepGuardrailError(
                f"Requested trial count ({planned_count}) exceeds absolute maximum ceiling of {ABSOLUTE_MAX_TRIALS}.",
                context={"planned_count": planned_count, "absolute_max": ABSOLUTE_MAX_TRIALS},
            )

        if planned_count > MAX_ORCHESTRATION_TRIALS:
            if self.is_autonomous:
                raise SweepGuardrailError(
                    f"Autonomous sweeps cannot exceed {MAX_ORCHESTRATION_TRIALS} trials (requested {planned_count}). "
                    "Override flag '--allow-extended-trials' is forbidden in autonomous mode.",
                    context={"planned_count": planned_count, "autonomous_limit": MAX_ORCHESTRATION_TRIALS},
                )
            if not self.allow_extended_trials:
                raise SweepGuardrailError(
                    f"Requested trial count ({planned_count}) exceeds standard limit of {MAX_ORCHESTRATION_TRIALS}. "
                    "Explicit authorization '--allow-extended-trials' required.",
                    context={"planned_count": planned_count, "standard_limit": MAX_ORCHESTRATION_TRIALS},
                )

        return self

    @classmethod
    def from_yaml(cls, file_path: str | Path, allow_extended_trials: bool = False) -> "SweepConfig":
        """Load and validate SweepConfig from YAML file."""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Sweep config file not found: {file_path}")
        with path.open("r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        if not isinstance(raw, dict):
            raise ValueError(f"Invalid YAML content in {file_path}; expected dict root.")
        if allow_extended_trials and not raw.get("allow_extended_trials"):
            raw["allow_extended_trials"] = True
        return cls.model_validate(raw)

    def to_yaml(self, file_path: str | Path) -> None:
        """Serialize SweepConfig to YAML file."""
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        dumped = self.model_dump(mode="json")
        with path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(dumped, f, sort_keys=False)


class TrialResult(BaseModel):
    """Result and metadata container for an individual executed trial."""

    model_config = ConfigDict(frozen=True)

    trial_id: str = Field(..., description="Unique trial experiment identifier.")
    trial_index: int = Field(..., description="0-based sequence index in the sweep.")
    parameters: dict[str, Any] = Field(..., description="Resolved parameter key-value pairs.")
    status: TrialStatus = Field(..., description="Terminal execution status.")
    nominal_sharpe: float | None = Field(default=None, description="Nominal Sharpe ratio if completed successfully.")
    metrics: dict[str, float] = Field(default_factory=dict, description="Summary performance and validation metrics.")
    duration_seconds: float = Field(default=0.0, description="Execution duration in seconds.")
    error_type: str | None = Field(default=None, description="Class name of exception if trial failed.")
    error_message: str | None = Field(default=None, description="Error message text if trial failed.")
    stack_trace: str | None = Field(default=None, description="Error stack trace if trial failed.")
    artifact_path: str | None = Field(default=None, description="Path to trial artifacts directory.")


class SweepResult(BaseModel):
    """Master result container for an orchestrated multi-experiment sweep."""

    model_config = ConfigDict(frozen=True)

    sweep_id: str = Field(..., description="Unique sweep identifier.")
    status: SweepStatus = Field(..., description="Terminal sweep status.")
    search_type: str = Field(..., description="Search method ('grid' or 'random').")
    search_seed: int = Field(..., description="Random seed used for generation.")
    configuration_digest: str = Field(..., description="Cryptographic SHA-256 digest of sweep definition.")
    n_planned: int = Field(..., description="Total candidate configurations generated.")
    n_attempted: int = Field(..., description="Candidate configurations that began execution.")
    n_successful: int = Field(..., description="Trials completing without uncaught exceptions.")
    n_failed: int = Field(..., description="Trials that raised execution exceptions.")
    n_valid_sharpe: int = Field(..., description="Successful trials with finite, valid Sharpe ratios.")
    trials_count: int = Field(..., description="Trial count passed to DSR (equals n_attempted).")
    best_trial_id: str | None = Field(default=None, description="Trial ID of best candidate.")
    best_nominal_sharpe: float | None = Field(default=None, description="Nominal Sharpe ratio of best candidate.")
    best_dsr: float | None = Field(default=None, description="Deflated Sharpe Ratio of best candidate.")
    sharpe_variance: float | None = Field(default=None, description="Empirical sample variance across valid trials.")
    dsr_reliable: bool = Field(default=True, description="Flag indicating if DSR variance sample was sufficient.")
    diagnostic: str | None = Field(default=None, description="Diagnostic notes if variance sample insufficient.")
    is_statistically_significant: bool = Field(default=False, description="True if DSR >= 0.95.")
    validation_status: str = Field(default="PENDING", description="Validation outcome string.")
    total_duration_seconds: float = Field(default=0.0, description="Total execution duration in seconds.")
    abort_reason: str | None = Field(default=None, description="Reason for abortion if circuit breaker tripped.")
    extended_trials_authorized: bool = Field(default=False, description="True if extended trials were authorized.")
    operator_identity: str | None = Field(default=None, description="Identity of authorizer if available.")
    manifest_path: str = Field(default="", description="Path to sweep_manifest.json.")
    checkpoint_path: str = Field(default="", description="Path to checkpoint.json.")
    trials: list[TrialResult] = Field(default_factory=list, description="Executed trial results.")
