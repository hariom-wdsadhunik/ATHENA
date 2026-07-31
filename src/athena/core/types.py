"""Core primitive type aliases, enumerations, and value objects for ATHENA v2.

Provides Level 0 type definitions shared across all ATHENA package layers.
"""

from datetime import datetime
from enum import Enum
from typing import TypeAlias

# Core Primitive Type Aliases
Symbol: TypeAlias = str
Timestamp: TypeAlias = datetime
FeatureName: TypeAlias = str


class TimeFrame(str, Enum):
    """Supported market time-series granularity timeframes."""

    TICK = "tick"
    MINUTE_1 = "1m"
    MINUTE_5 = "5m"
    MINUTE_15 = "15m"
    HOUR_1 = "1h"
    DAY_1 = "1d"


class BarField(str, Enum):
    """Standard OHLCV column field identifiers."""

    TIMESTAMP = "timestamp"
    SYMBOL = "symbol"
    OPEN = "open"
    HIGH = "high"
    LOW = "low"
    CLOSE = "close"
    VOLUME = "volume"


class TradeSide(str, Enum):
    """Market order or trade side aggressor direction."""

    BUY = "BUY"
    SELL = "SELL"


class ExecutionType(str, Enum):
    """Backtest simulation order execution type."""

    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
