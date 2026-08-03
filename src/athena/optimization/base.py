"""Base Abstract Optimizer class for ATHENA v2."""

import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from athena.core.exceptions import AthenaOptimizationError
from athena.optimization.builder import SearchSpace
from athena.optimization.result import OptimizationResult, OptimizationTrial


class AbstractOptimizer(ABC):
    """Abstract base class for hyperparameter optimization engines."""

    def __init__(
        self,
        metric_name: str = "sharpe_ratio",
        mode: str = "max",
        early_stopping_rounds: int | None = None,
        min_delta: float = 0.001,
        n_jobs: int = 1,
        seed: int = 42,
    ) -> None:
        """Initialize AbstractOptimizer base parameters.

        Args:
            metric_name: Primary objective metric to evaluate (e.g., 'sharpe_ratio').
            mode: Optimization goal ('max' to maximize, 'min' to minimize).
            early_stopping_rounds: Optional patience count for early stopping.
            min_delta: Minimum metric improvement threshold to reset early stopping counter.
            n_jobs: Number of parallel execution workers.
            seed: Random seed for deterministic reproducibility.
        """
        if mode not in ("max", "min"):
            raise AthenaOptimizationError(f"Invalid mode '{mode}'. Expected 'max' or 'min'.")
        self.metric_name = metric_name
        self.mode = mode
        self.early_stopping_rounds = early_stopping_rounds
        self.min_delta = min_delta
        self.n_jobs = max(1, n_jobs)
        self.seed = seed

    @abstractmethod
    def optimize(
        self,
        objective_fn: Callable[[dict[str, Any]], float],
        search_space: dict[str, Any] | SearchSpace,
    ) -> OptimizationResult:
        """Polymorphically execute hyperparameter optimization.

        Args:
            objective_fn: Function mapping candidate parameter dict -> float metric score.
            search_space: Hyperparameter search space mapping or SearchSpace instance.

        Returns:
            OptimizationResult containing best trial, parameters, score, and all trial logs.
        """
        pass

    def _is_better(self, score: float, best_score: float) -> bool:
        """Return True if score improves upon best_score by at least min_delta."""
        if self.mode == "max":
            return score > best_score + self.min_delta
        return score < best_score - self.min_delta

    def _evaluate_candidates(
        self,
        objective_fn: Callable[[dict[str, Any]], float],
        candidates: list[dict[str, Any]],
        method_name: str,
    ) -> OptimizationResult:
        """Evaluate candidate parameter combinations with optional early stopping and parallelism.

        Args:
            objective_fn: Function mapping params -> metric_score.
            candidates: Sequence of candidate parameter dicts.
            method_name: Optimizer method label.

        Returns:
            OptimizationResult with best trial and execution history.
        """
        if not candidates:
            raise AthenaOptimizationError("No candidate parameter combinations to evaluate.")

        start_time = time.perf_counter()
        all_trials: list[OptimizationTrial] = []
        best_score = float("-inf") if self.mode == "max" else float("inf")
        best_trial: OptimizationTrial | None = None
        no_improvement_count = 0
        early_stopped = False

        if self.n_jobs > 1:
            # Parallel execution
            def wrapper(idx_param: tuple[int, dict[str, Any]]) -> OptimizationTrial:
                idx, params = idx_param
                t0 = time.perf_counter()
                try:
                    score = objective_fn(params)
                    status = "COMPLETE"
                except Exception as err:
                    score = float("-inf") if self.mode == "max" else float("inf")
                    status = f"FAILED: {err}"
                dt = time.perf_counter() - t0
                return OptimizationTrial(
                    trial_id=idx,
                    parameters=params,
                    metric_score=score,
                    execution_time=dt,
                    status=status,
                )

            with ThreadPoolExecutor(max_workers=self.n_jobs) as executor:
                futures = {executor.submit(wrapper, (i, params)): i for i, params in enumerate(candidates)}
                results_map: dict[int, OptimizationTrial] = {}
                for future in as_completed(futures):
                    trial = future.result()
                    results_map[trial.trial_id] = trial

            # Process trials sequentially by index for deterministic evaluation
            for i in range(len(candidates)):
                trial = results_map[i]
                all_trials.append(trial)

                if best_trial is None or self._is_better(trial.metric_score, best_score):
                    best_score = trial.metric_score
                    best_trial = trial
                    no_improvement_count = 0
                else:
                    no_improvement_count += 1

                if self.early_stopping_rounds is not None and no_improvement_count >= self.early_stopping_rounds:
                    early_stopped = True
                    break
        else:
            # Sequential execution
            for i, params in enumerate(candidates):
                t0 = time.perf_counter()
                try:
                    score = objective_fn(params)
                    status = "COMPLETE"
                except Exception as err:
                    score = float("-inf") if self.mode == "max" else float("inf")
                    status = f"FAILED: {err}"
                dt = time.perf_counter() - t0
                trial = OptimizationTrial(
                    trial_id=i,
                    parameters=params,
                    metric_score=score,
                    execution_time=dt,
                    status=status,
                )
                all_trials.append(trial)

                if best_trial is None or self._is_better(score, best_score):
                    best_score = score
                    best_trial = trial
                    no_improvement_count = 0
                else:
                    no_improvement_count += 1

                if self.early_stopping_rounds is not None and no_improvement_count >= self.early_stopping_rounds:
                    early_stopped = True
                    break

        total_duration = time.perf_counter() - start_time
        if best_trial is None:
            best_trial = all_trials[0]

        return OptimizationResult(
            best_trial=best_trial,
            best_parameters=best_trial.parameters,
            best_score=best_trial.metric_score,
            all_trials=all_trials,
            total_trials=len(all_trials),
            execution_time=total_duration,
            search_space_size=len(candidates),
            metadata={
                "method": method_name,
                "mode": self.mode,
                "early_stopped": early_stopped,
                "n_jobs": self.n_jobs,
                "seed": self.seed,
            },
        )
