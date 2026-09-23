"""Sweep detection and setup tracking for Strategy S001.

Detects M5 liquidity sweeps of active H4 fractal levels with return-inside confirmation,
penetration limits, and confirmation window bounds.
"""

from datetime import datetime

from athena.strategy.s001.models import (
    FractalLevel,
    LevelState,
    LevelType,
    SignalDirection,
    SweepSetup,
)


class SweepDetector:
    """Detects and validates M5 liquidity sweeps against active H4 levels.

    Rules:
    - Bearish (Short): M5 High > H4 High level.
      Must return inside (M5 Close <= level) within 3 M5 bars.
      Max penetration <= 1.0 * H4 ATR14. Exceeding is a breakout invalidation.
    - Bullish (Long): M5 Low < H4 Low level.
      Must return inside (M5 Close >= level) within 3 M5 bars.
      Max penetration <= 1.0 * H4 ATR14. Exceeding is a breakout invalidation.
    - Confirmation window: Maximum 12 M5 bars from sweep inception.
    """

    def __init__(
        self,
        return_window: int = 3,
        max_penetration_mult: float = 1.0,
        confirmation_window: int = 12,
    ) -> None:
        self.return_window = return_window
        self.max_penetration_mult = max_penetration_mult
        self.confirmation_window = confirmation_window

    def check_initial_sweep(
        self,
        level: FractalLevel,
        bar_idx: int,
        bar_time: datetime,
        high: float,
        low: float,
        close: float,
    ) -> SweepSetup | None:
        """Check if an M5 bar initiates a valid liquidity sweep of an active H4 level."""
        if not level.is_active:
            return None

        h4_atr = level.atr_h4 if level.atr_h4 > 0.0 else 1.0
        max_pen = self.max_penetration_mult * h4_atr

        # Bearish / Short sweep: M5 High exceeds H4 High level
        if level.level_type == LevelType.HIGH and high > level.price:
            penetration = high - level.price
            if penetration > max_pen:
                # Breakout invalidation
                level.state = LevelState.INVALIDATED
                return None

            setup = SweepSetup(
                setup_id=f"SWP_{level.level_id}_{bar_idx}",
                level=level,
                direction=SignalDirection.SHORT,
                sweep_bar_index=bar_idx,
                sweep_time=bar_time,
                extreme_price=high,
                returned_inside=(close <= level.price),
                return_bar_index=bar_idx if close <= level.price else None,
                return_time=bar_time if close <= level.price else None,
            )
            level.state = LevelState.SWEPT
            return setup

        # Bullish / Long sweep: M5 Low goes below H4 Low level
        if level.level_type == LevelType.LOW and low < level.price:
            penetration = level.price - low
            if penetration > max_pen:
                # Breakout invalidation
                level.state = LevelState.INVALIDATED
                return None

            setup = SweepSetup(
                setup_id=f"SWP_{level.level_id}_{bar_idx}",
                level=level,
                direction=SignalDirection.LONG,
                sweep_bar_index=bar_idx,
                sweep_time=bar_time,
                extreme_price=low,
                returned_inside=(close >= level.price),
                return_bar_index=bar_idx if close >= level.price else None,
                return_time=bar_time if close >= level.price else None,
            )
            level.state = LevelState.SWEPT
            return setup

        return None

    def update_setup(
        self,
        setup: SweepSetup,
        bar_idx: int,
        bar_time: datetime,
        high: float,
        low: float,
        close: float,
    ) -> bool:
        """Update an ongoing sweep setup with new M5 bar data.

        Returns True if setup is still valid and active, False if invalidated.
        """
        if setup.is_invalidated:
            return False

        h4_atr = setup.level.atr_h4 if setup.level.atr_h4 > 0.0 else 1.0
        max_pen = self.max_penetration_mult * h4_atr
        elapsed_bars = bar_idx - setup.sweep_bar_index

        # Update extreme price and check penetration ceiling
        if setup.direction == SignalDirection.SHORT:
            if high > setup.extreme_price:
                setup.extreme_price = high
            if high - setup.level.price > max_pen:
                setup.is_invalidated = True
                setup.invalidation_reason = "PENETRATION_EXCEEDED"
                setup.level.state = LevelState.INVALIDATED
                return False
        else:
            if low < setup.extreme_price:
                setup.extreme_price = low
            if setup.level.price - low > max_pen:
                setup.is_invalidated = True
                setup.invalidation_reason = "PENETRATION_EXCEEDED"
                setup.level.state = LevelState.INVALIDATED
                return False

        # Check return-inside if not yet returned
        if not setup.returned_inside:
            if elapsed_bars > self.return_window:
                setup.is_invalidated = True
                setup.invalidation_reason = "RETURN_INSIDE_TIMEOUT"
                setup.level.state = LevelState.INVALIDATED
                return False

            is_short_return = setup.direction == SignalDirection.SHORT and close <= setup.level.price
            is_long_return = setup.direction == SignalDirection.LONG and close >= setup.level.price
            if is_short_return or is_long_return:
                setup.returned_inside = True
                setup.return_bar_index = bar_idx
                setup.return_time = bar_time

        # Check maximum confirmation window from sweep inception
        if elapsed_bars > self.confirmation_window:
            setup.is_invalidated = True
            setup.invalidation_reason = "CONFIRMATION_WINDOW_EXPIRED"
            setup.level.state = LevelState.EXPIRED
            return False

        return True
