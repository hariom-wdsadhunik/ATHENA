"""Hyperparameter Optimization Engine package for ATHENA v2.

Provides Level 6.5 optimization engines, polymorphic factory creation, trial containers, and search space builders.
"""

from athena.optimization.base import AbstractOptimizer
from athena.optimization.bayesian import BayesianOptimizer
from athena.optimization.builder import SearchSpace
from athena.optimization.grid import GridSearchOptimizer
from athena.optimization.random_search import RandomSearchOptimizer
from athena.optimization.registry import OPTIMIZER_REGISTRY, create_optimizer
from athena.optimization.result import OptimizationResult, OptimizationTrial

__all__ = [
    "OPTIMIZER_REGISTRY",
    "AbstractOptimizer",
    "BayesianOptimizer",
    "GridSearchOptimizer",
    "OptimizationResult",
    "OptimizationTrial",
    "RandomSearchOptimizer",
    "SearchSpace",
    "create_optimizer",
]
