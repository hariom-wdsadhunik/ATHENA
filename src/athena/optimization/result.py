"""Optimization Result and Trial Containers for ATHENA v2."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class OptimizationTrial:
    """Container representing a single hyperparameter evaluation trial.

    Attributes:
        trial_id: Integer trial index.
        parameters: Candidate hyperparameter dictionary.
        metric_score: Primary evaluation metric score achieved.
        execution_time: Duration of trial evaluation in seconds.
        status: Trial status ("COMPLETE", "FAILED", "EARLY_STOPPED").
        metadata: Optional contextual metadata dict.
    """

    trial_id: int
    parameters: dict[str, Any]
    metric_score: float
    execution_time: float = 0.0
    status: str = "COMPLETE"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OptimizationResult:
    """Container representing the complete hyperparameter optimization run outcome.

    Attributes:
        best_trial: Top-performing OptimizationTrial.
        best_parameters: Optimal hyperparameter dictionary.
        best_score: Optimal primary metric score.
        all_trials: Sequence of all executed trials.
        total_trials: Total count of evaluated trials.
        execution_time: Total optimization duration in seconds.
        search_space_size: Total potential parameter space size.
        metadata: Additional run metadata (method, early_stopped, etc.).
    """

    best_trial: OptimizationTrial
    best_parameters: dict[str, Any]
    best_score: float
    all_trials: list[OptimizationTrial]
    total_trials: int
    execution_time: float
    search_space_size: int
    metadata: dict[str, Any] = field(default_factory=dict)
