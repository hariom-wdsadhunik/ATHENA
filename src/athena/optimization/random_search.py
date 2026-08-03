"""Random Search Hyperparameter Optimizer for ATHENA v2."""

from collections.abc import Callable
from typing import Any

import numpy as np

from athena.optimization.base import AbstractOptimizer
from athena.optimization.builder import SearchSpace
from athena.optimization.result import OptimizationResult


class RandomSearchOptimizer(AbstractOptimizer):
    """Deterministic Random Sampling Hyperparameter Optimizer."""

    def __init__(
        self,
        n_iter: int = 10,
        metric_name: str = "sharpe_ratio",
        mode: str = "max",
        early_stopping_rounds: int | None = None,
        min_delta: float = 0.001,
        n_jobs: int = 1,
        seed: int = 42,
    ) -> None:
        """Initialize RandomSearchOptimizer parameters.

        Args:
            n_iter: Total random samples to draw from search space.
            metric_name: Primary objective metric name.
            mode: Optimization mode ('max' or 'min').
            early_stopping_rounds: Early stopping patience count.
            min_delta: Minimum metric improvement threshold.
            n_jobs: Worker threads count.
            seed: Random seed for deterministic reproducibility.
        """
        super().__init__(
            metric_name=metric_name,
            mode=mode,
            early_stopping_rounds=early_stopping_rounds,
            min_delta=min_delta,
            n_jobs=n_jobs,
            seed=seed,
        )
        self.n_iter = max(1, n_iter)

    def optimize(
        self,
        objective_fn: Callable[[dict[str, Any]], float],
        search_space: dict[str, Any] | SearchSpace,
    ) -> OptimizationResult:
        """Deterministically sample n_iter parameter combinations from search_space.

        Args:
            objective_fn: Objective evaluation function.
            search_space: Dictionary or SearchSpace mapping parameters to candidates.

        Returns:
            OptimizationResult containing best parameters and trial logs.
        """
        space = search_space if isinstance(search_space, SearchSpace) else SearchSpace(search_space)
        rng = np.random.default_rng(self.seed)
        candidates = space.sample_random_combinations(self.n_iter, rng=rng)
        return self._evaluate_candidates(objective_fn, candidates, method_name="random")
