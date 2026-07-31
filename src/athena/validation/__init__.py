"""Validation Engine package for ATHENA v2.

Provides Level 6 statistical hypothesis testing, Probabilistic & Deflated Sharpe Ratio gates,
and Combinatorial Purged Cross-Validation (CPCV).
"""

from athena.validation.cross_val import CVSplit, CombinatorialPurgedCV
from athena.validation.statistical import StatisticalValidator, calculate_dsr, calculate_psr

__all__ = [
    "CVSplit",
    "CombinatorialPurgedCV",
    "StatisticalValidator",
    "calculate_dsr",
    "calculate_psr",
]
