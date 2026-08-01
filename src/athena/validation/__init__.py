"""Validation Engine package for ATHENA v2.

Provides Level 6 statistical hypothesis testing, Probabilistic & Deflated Sharpe Ratio gates,
Combinatorial Purged Cross-Validation (CPCV), Walk Forward Validation Engine,
Monte Carlo Validation Engine, and VALIDATOR_REGISTRY.
"""

from athena.validation.base import AbstractValidator
from athena.validation.cross_val import (
    CombinatorialPurgedCV,
    CPCVPathReconstructor,
    CPCVPathResult,
    CPCVResult,
    CPCVSplit,
    CPCVSplitter,
    CPCVValidator,
    CVSplit,
)
from athena.validation.monte_carlo import (
    MonteCarloResampler,
    MonteCarloResamplingMethod,
    MonteCarloResult,
    MonteCarloValidator,
)
from athena.validation.registry import VALIDATOR_REGISTRY, create_validator
from athena.validation.statistical import StatisticalValidator, calculate_dsr, calculate_psr
from athena.validation.walk_forward import (
    WalkForwardResult,
    WalkForwardSplit,
    WalkForwardValidator,
    WalkForwardWindowType,
)

__all__ = [
    "AbstractValidator",
    "CPCVSplitter",
    "CPCVPathReconstructor",
    "CPCVValidator",
    "CPCVSplit",
    "CPCVPathResult",
    "CPCVResult",
    "CVSplit",
    "CombinatorialPurgedCV",
    "MonteCarloResampler",
    "MonteCarloResamplingMethod",
    "MonteCarloResult",
    "MonteCarloValidator",
    "StatisticalValidator",
    "VALIDATOR_REGISTRY",
    "WalkForwardResult",
    "WalkForwardSplit",
    "WalkForwardValidator",
    "WalkForwardWindowType",
    "calculate_dsr",
    "calculate_psr",
    "create_validator",
]
