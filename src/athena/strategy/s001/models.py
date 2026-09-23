"""Data models, enumerations, and configuration for Strategy S001.

Strategy: H4 Liquidity Sweep + M5 Engulfing
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class LevelState(StrEnum):
    """Lifecycle states of an H4 Williams Fractal level."""

    CANDIDATE = "CANDIDATE"      # Formed at t, but waiting for t+2 close
    ACTIVE = "ACTIVE"            # Confirmed after t+2 close, available for M5 sweeps
    SWEPT = "SWEPT"              # Swept by M5 price and awaiting confirmation
    MITIGATED = "MITIGATED"      # Generated a valid trade or filled
    EXPIRED = "EXPIRED"          # Surpassed 60 H4 bars without trade
    INVALIDATED = "INVALIDATED"  # Penetration exceeded 1.0 * H4 ATR or broken
    DISCARDED = "DISCARDED"      # Replaced during deduplication (within 0.5 * H4 ATR)


class LevelType(StrEnum):
    """Fractal level polarity."""

    HIGH = "HIGH"
    LOW = "LOW"


class SignalDirection(StrEnum):
    """Direction of generated trade signals."""

    LONG = "LONG"
    SHORT = "SHORT"


@dataclass
class FractalLevel:
    """Represents a confirmed or candidate H4 Williams Fractal price level."""

    level_id: str
    level_type: LevelType
    price: float
    bar_index: int                       # H4 bar index t where peak/trough formed
    formation_time: datetime             # H4 bar t timestamp
    confirmation_bar_index: int          # H4 bar index t+2
    confirmation_time: datetime          # Exact timestamp when t+2 closed
    expiry_bar_index: int                # H4 bar index t + 60
    state: LevelState = LevelState.CANDIDATE
    atr_h4: float = 0.0

    @property
    def is_active(self) -> bool:
        """Return True if level is currently active and eligible for sweep."""
        return self.state == LevelState.ACTIVE


@dataclass
class SweepSetup:
    """Tracks an ongoing M5 liquidity sweep against an active H4 level."""

    setup_id: str
    level: FractalLevel
    direction: SignalDirection          # SHORT if high swept, LONG if low swept
    sweep_bar_index: int                # M5 bar index where level was first breached
    sweep_time: datetime                # Timestamp of first breach
    extreme_price: float                # Maximum high (for high sweep) or minimum low (for low sweep)
    returned_inside: bool = False       # True if M5 bar closed back inside within 3 bars
    return_bar_index: int | None = None
    return_time: datetime | None = None
    is_invalidated: bool = False
    invalidation_reason: str | None = None


@dataclass
class S001SignalRecord:
    """Immutable audit record of an S001 signal occurrence."""

    signal_id: str
    symbol: str
    timeframe: str
    level_id: str
    direction: SignalDirection
    sweep_time: datetime
    confirmation_time: datetime
    entry_time: datetime
    entry_price: float
    stop_loss: float
    take_profit: float
    risk_reward: float
    stop_distance: float
    atr_m5: float
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class S001Config:
    """Configuration hyperparameters for S001 strategy.

    Explicitly separates:
    - SOURCE-REPORTED METADATA: Historical reference values from original YouTube description.
    - SOURCE-SPECIFIED PARAMETERS: Structural trading rules specified by the source.
    - ATHENA BASELINE PARAMETERS: Quantitative scientific baseline parameters defined by ATHENA.
    """

    # --- SOURCE-REPORTED METADATA (REFERENCE ONLY) ---
    source_reported_win_rate: float = 0.486         # Source-reported win rate (~48.6%)
    source_reported_sample_size: int = 111          # Source-reported sample size (111 backtested trades)
    source_reported_rr: float = 2.0                 # Source-reported reward-to-risk ratio (1:2)

    # --- SOURCE-SPECIFIED PARAMETERS ---
    fractal_period: int = 2                         # Strict 5-bar Williams Fractal (2 left, 1 center, 2 right)
    risk_reward: float = 2.0                        # 1:2 Risk-to-Reward ratio

    # --- ATHENA BASELINE PARAMETERS ---
    fractal_expiry_h4: int = 60                     # Level expires after 60 H4 bars
    level_dedup_atr: float = 0.5                    # Replace older level if within 0.5 * H4 ATR14
    sweep_return_window: int = 3                    # M5 bar must return inside level within 3 bars
    max_sweep_penetration_atr_h4: float = 1.0       # Max penetration 1.0 * H4 ATR14 (exceeding is breakout)
    confirmation_window_m5: int = 12                # Max 12 M5 bars from return-inside to engulfing
    engulfing_body_multiplier: float = 1.1          # Current engulfing body >= 1.1 * previous body
    sl_buffer_atr_m5: float = 0.1                   # SL set at sweep extreme +/- 0.1 * M5 ATR14
    minimum_stop_atr_m5: float = 1.5                # Stop distance must strictly exceed 1.5 * M5 ATR14
    max_hold_m5: int = 144                          # Maximum hold duration in M5 bars
    max_positions_per_symbol: int = 1               # Position concurrency cap per symbol

    # Context / Execution dataset bindings
    h4_dataset_id: str = "DS_000005"
    m5_dataset_id: str = "DS_000002"

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a dictionary."""
        return {
            "source_reported_win_rate": self.source_reported_win_rate,
            "source_reported_sample_size": self.source_reported_sample_size,
            "source_reported_rr": self.source_reported_rr,
            "fractal_period": self.fractal_period,
            "risk_reward": self.risk_reward,
            "fractal_expiry_h4": self.fractal_expiry_h4,
            "level_dedup_atr": self.level_dedup_atr,
            "sweep_return_window": self.sweep_return_window,
            "max_sweep_penetration_atr_h4": self.max_sweep_penetration_atr_h4,
            "confirmation_window_m5": self.confirmation_window_m5,
            "engulfing_body_multiplier": self.engulfing_body_multiplier,
            "sl_buffer_atr_m5": self.sl_buffer_atr_m5,
            "minimum_stop_atr_m5": self.minimum_stop_atr_m5,
            "max_hold_m5": self.max_hold_m5,
            "max_positions_per_symbol": self.max_positions_per_symbol,
            "h4_dataset_id": self.h4_dataset_id,
            "m5_dataset_id": self.m5_dataset_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "S001Config":
        """Deserialize configuration from a dictionary."""
        valid_keys = {
            "source_reported_win_rate",
            "source_reported_sample_size",
            "source_reported_rr",
            "fractal_period",
            "risk_reward",
            "fractal_expiry_h4",
            "level_dedup_atr",
            "sweep_return_window",
            "max_sweep_penetration_atr_h4",
            "confirmation_window_m5",
            "engulfing_body_multiplier",
            "sl_buffer_atr_m5",
            "minimum_stop_atr_m5",
            "max_hold_m5",
            "max_positions_per_symbol",
            "h4_dataset_id",
            "m5_dataset_id",
        }
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)
