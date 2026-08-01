"""Validation engine registry and factory for ATHENA v2.

Provides a thread-safe VALIDATOR_REGISTRY mapping configuration mode names
to concrete AbstractValidator implementation classes, and a factory method.
"""

from typing import Any, cast

from athena.config.schema import ValidationConfig
from athena.core.registry import Registry
from athena.validation.base import AbstractValidator
from athena.validation.cross_val import CPCVValidator
from athena.validation.monte_carlo import MonteCarloValidator
from athena.validation.statistical import StatisticalValidator
from athena.validation.walk_forward import WalkForwardValidator

VALIDATOR_REGISTRY: Registry[AbstractValidator] = Registry("validators")

VALIDATOR_REGISTRY.register("statistical")(cast(Any, StatisticalValidator))
VALIDATOR_REGISTRY.register("walk_forward")(cast(Any, WalkForwardValidator))
VALIDATOR_REGISTRY.register("cpcv")(cast(Any, CPCVValidator))
VALIDATOR_REGISTRY.register("monte_carlo")(cast(Any, MonteCarloValidator))


def create_validator(config: ValidationConfig) -> AbstractValidator:
    """Factory method creating an AbstractValidator instance resolved from VALIDATOR_REGISTRY.

    Args:
        config: ValidationConfig instance from ExperimentConfig.

    Returns:
        Instantiated AbstractValidator subclass instance.
    """
    mode = config.mode.lower()
    validator_cls = VALIDATOR_REGISTRY.get(mode)

    if mode == "walk_forward":
        wf_cls = cast(type[WalkForwardValidator], validator_cls)
        wf_cfg = config.walk_forward
        if wf_cfg is not None:
            return wf_cls(
                window_type=wf_cfg.window_type,
                train_window_size=wf_cfg.train_window_size,
                test_window_size=wf_cfg.test_window_size,
                step_size=wf_cfg.step_size,
                purge_window=wf_cfg.purge_window,
            )
        return wf_cls()
    elif mode == "cpcv":
        cpcv_cls = cast(type[CPCVValidator], validator_cls)
        cpcv_cfg = config.cpcv
        if cpcv_cfg is not None:
            return cpcv_cls(
                n_splits=cpcv_cfg.n_splits,
                k_test_folds=cpcv_cfg.k_test_folds,
                purge_window=cpcv_cfg.purge_window,
                embargo_window=cpcv_cfg.embargo_window,
            )
        return cpcv_cls()
    elif mode == "monte_carlo":
        mc_cls = cast(type[MonteCarloValidator], validator_cls)
        mc_cfg = config.monte_carlo
        if mc_cfg is not None:
            return mc_cls(
                iterations=mc_cfg.iterations,
                resampling_method=mc_cfg.resampling_method,
                random_seed=mc_cfg.random_seed,
                confidence_level=mc_cfg.confidence_level,
                block_length=mc_cfg.block_length,
            )
        return mc_cls()
    else:
        stat_cls = cast(type[StatisticalValidator], validator_cls)
        return stat_cls(
            benchmark_sharpe=config.benchmark_sharpe,
            confidence_level=config.confidence_level,
        )
