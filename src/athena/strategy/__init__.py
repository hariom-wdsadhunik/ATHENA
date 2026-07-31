"""Strategy SDK package for ATHENA v2.

Provides Level 4 quantitative strategy abstractions, SignalDataFrame containers,
and reference alpha generation strategies.
"""

from athena.strategy.base import AbstractStrategy, SignalDataFrame
from athena.strategy.signals import MeanReversionStrategy, TrendFollowingStrategy

__all__ = [
    "AbstractStrategy",
    "MeanReversionStrategy",
    "SignalDataFrame",
    "TrendFollowingStrategy",
]
