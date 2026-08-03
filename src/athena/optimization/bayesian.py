"""Bayesian Optimization Engine Stub Interface for ATHENA v2 (ENG-16 placeholder)."""

from collections.abc import Callable
from typing import Any

from athena.optimization.base import AbstractOptimizer
from athena.optimization.builder import SearchSpace
from athena.optimization.result import OptimizationResult


class BayesianOptimizer(AbstractOptimizer):
    """Bayesian Optimization Engine Stub Interface.

    Implementation will be delivered in ENG-16 (Gaussian Processes / Sequential Model-Based Optimization).
    """

    def optimize(
        self,
        objective_fn: Callable[[dict[str, Any]], float],
        search_space: dict[str, Any] | SearchSpace,
    ) -> OptimizationResult:
        """Raise NotImplementedError indicating ENG-16 implementation milestone.

        Raises:
            NotImplementedError: Bayesian Optimization will be implemented in ENG-16.
        """
        raise NotImplementedError("Bayesian Optimization will be implemented in ENG-16.")
