"""Grid Search Hyperparameter Optimizer for ATHENA v2."""

from collections.abc import Callable
from typing import Any

from athena.optimization.base import AbstractOptimizer
from athena.optimization.builder import SearchSpace
from athena.optimization.result import OptimizationResult


class GridSearchOptimizer(AbstractOptimizer):
    """Exhaustive Cartesian Grid Search Hyperparameter Optimizer."""

    def optimize(
        self,
        objective_fn: Callable[[dict[str, Any]], float],
        search_space: dict[str, Any] | SearchSpace,
    ) -> OptimizationResult:
        """Exhaustively evaluate all Cartesian product combinations of search_space.

        Args:
            objective_fn: Objective evaluation function.
            search_space: Dictionary or SearchSpace mapping parameters to candidates.

        Returns:
            OptimizationResult containing best parameters and trial logs.
        """
        space = search_space if isinstance(search_space, SearchSpace) else SearchSpace(search_space)
        candidates = space.generate_grid_combinations()
        return self._evaluate_candidates(objective_fn, candidates, method_name="grid")
