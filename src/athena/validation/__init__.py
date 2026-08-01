"""Validation Engine package for ATHENA v2.

Provides Level 6 statistical hypothesis testing, Probabilistic & Deflated Sharpe Ratio gates,
Combinatorial Purged Cross-Validation (CPCV), and Walk Forward Validation Engine.
"""

from athena.validation.base import AbstractValidator
from athena.validation.cross_val import CombinatorialPurgedCV, CVSplit
from athena.validation.statistical import StatisticalValidator, calculate_dsr, calculate_psr
from athena.validation.walk_forward import (
    WalkForwardResult,
    WalkForwardSplit,
    WalkForwardValidator,
    WalkForwardWindowType,
)

__all__ = [
    "AbstractValidator",
    "CVSplit",
    "CombinatorialPurgedCV",
    "StatisticalValidator",
    "WalkForwardResult",
    "WalkForwardSplit",
    "WalkForwardValidator",
    "WalkForwardWindowType",
    "calculate_dsr",
    "calculate_psr",
]
