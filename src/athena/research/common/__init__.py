"""ATHENA Research Common Infrastructure.

Exposes shared, reusable components for causal market research programs.
"""

from athena.research.common.exceptions import InsufficientPreSampleError
from athena.research.common.volatility import (
    CALCULATION_VERSION,
    CANONICAL_MINIMUM_WARMUP_DAYS,
    CausalATRCalculator,
    CausalATRProvenance,
    DailyBar,
    PreSampleWindowConfig,
    extract_daily_bar,
)

__all__ = [
    "CALCULATION_VERSION",
    "CANONICAL_MINIMUM_WARMUP_DAYS",
    "CausalATRCalculator",
    "CausalATRProvenance",
    "DailyBar",
    "InsufficientPreSampleError",
    "PreSampleWindowConfig",
    "extract_daily_bar",
]
