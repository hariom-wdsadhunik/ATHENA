"""Optimizer Registry and Polymorphic Factory for ATHENA v2."""

from typing import Any

from athena.config.schema import OptimizationConfig
from athena.core.exceptions import AthenaOptimizationError
from athena.optimization.base import AbstractOptimizer
from athena.optimization.bayesian import BayesianOptimizer
from athena.optimization.grid import GridSearchOptimizer
from athena.optimization.random_search import RandomSearchOptimizer

OPTIMIZER_REGISTRY: dict[str, type[AbstractOptimizer]] = {
    "grid": GridSearchOptimizer,
    "grid_search": GridSearchOptimizer,
    "random": RandomSearchOptimizer,
    "random_search": RandomSearchOptimizer,
    "bayesian": BayesianOptimizer,
    "bayesian_optimization": BayesianOptimizer,
}


def create_optimizer(config: OptimizationConfig | dict[str, Any]) -> AbstractOptimizer:
    """Polymorphically instantiate an AbstractOptimizer implementation from config.

    Args:
        config: OptimizationConfig instance or configuration dictionary.

    Returns:
        Concrete AbstractOptimizer instance (GridSearchOptimizer, RandomSearchOptimizer, etc.).

    Raises:
        AthenaOptimizationError: If method is unregistered or configuration is invalid.
    """
    if isinstance(config, OptimizationConfig):
        cfg_dict = config.model_dump()
    elif isinstance(config, dict):
        cfg_dict = dict(config)
    else:
        raise AthenaOptimizationError(f"Invalid optimization config type '{type(config)}'.")

    method = str(cfg_dict.get("method", "grid")).lower().strip()
    if method not in OPTIMIZER_REGISTRY:
        raise AthenaOptimizationError(
            f"Unregistered optimization method '{method}'. Available options: {sorted(OPTIMIZER_REGISTRY.keys())}."
        )

    optimizer_cls = OPTIMIZER_REGISTRY[method]

    # Extract class-specific kwargs
    metric_name = str(cfg_dict.get("metric_name", "sharpe_ratio"))
    mode = str(cfg_dict.get("mode", "max"))
    early_stopping_rounds = cfg_dict.get("early_stopping_rounds")
    if early_stopping_rounds is not None:
        early_stopping_rounds = int(early_stopping_rounds)
    min_delta = float(cfg_dict.get("min_delta", 0.001))
    n_jobs = int(cfg_dict.get("n_jobs", 1))
    seed = int(cfg_dict.get("seed", 42))

    if issubclass(optimizer_cls, RandomSearchOptimizer):
        n_iter = int(cfg_dict.get("n_iter", 10))
        return RandomSearchOptimizer(
            n_iter=n_iter,
            metric_name=metric_name,
            mode=mode,
            early_stopping_rounds=early_stopping_rounds,
            min_delta=min_delta,
            n_jobs=n_jobs,
            seed=seed,
        )

    return optimizer_cls(
        metric_name=metric_name,
        mode=mode,
        early_stopping_rounds=early_stopping_rounds,
        min_delta=min_delta,
        n_jobs=n_jobs,
        seed=seed,
    )
