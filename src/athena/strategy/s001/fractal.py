"""Williams Fractal indicator and level lifecycle manager for Strategy S001.

Strict 5-bar Williams Fractal with confirmation lag, deduplication, and expiry.
"""

import bisect
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pyarrow as pa

from athena.core.exceptions import StrategyExecutionError
from athena.strategy.s001.models import FractalLevel, LevelState, LevelType


class WilliamsFractalIndicator:
    """Computes strict 5-bar Williams Fractals on H4 data with zero look-ahead bias.

    Invariants:
    1. STRICT 5-BAR FRACTAL:
       - High fractal requires ALL 4 comparisons to be strictly greater:
         High[t] > High[t-2] and High[t] > High[t-1] and High[t] > High[t+1] and High[t] > High[t+2].
         If any outer or inner comparison is equal (e.g. High[t] == High[t-2]), fractal is rejected.
       - Low fractal requires ALL 4 comparisons to be strictly less:
         Low[t] < Low[t-2] and Low[t] < Low[t-1] and Low[t] < Low[t+1] and Low[t] < Low[t+2].
         If any outer or inner comparison is equal (e.g. Low[t] == Low[t-2]), fractal is rejected.
    2. Confirmation lag: Fractal at bar t only becomes ACTIVE at/after CloseTimestamp(t+2).
    3. Deduplication: If two active levels of same type form within 0.5 * H4 ATR14,
       the older level is replaced by the newer level (DISCARDED).
    4. Expiry: Levels expire after 60 H4 bars.
    """

    def __init__(
        self,
        period: int = 2,
        expiry_bars: int = 60,
        dedup_atr_mult: float = 0.5,
        atr_period: int = 14,
        bar_duration: timedelta = timedelta(hours=4),
    ) -> None:
        if period != 2:
            raise StrategyExecutionError(f"S001 strictly requires 5-bar Williams Fractal (period=2), got {period}")
        self.period = period
        self.expiry_bars = expiry_bars
        self.dedup_atr_mult = dedup_atr_mult
        self.atr_period = atr_period
        self.bar_duration = bar_duration

    def compute_atr(
        self,
        high: np.ndarray[Any, np.dtype[np.float64]],
        low: np.ndarray[Any, np.dtype[np.float64]],
        close: np.ndarray[Any, np.dtype[np.float64]],
    ) -> np.ndarray[Any, np.dtype[np.float64]]:
        """Compute causal ATR14 on price arrays."""
        n = len(close)
        atr = np.full(n, np.nan, dtype=np.float64)
        if n <= self.atr_period:
            return atr

        tr = np.zeros(n, dtype=np.float64)
        tr[0] = high[0] - low[0]
        tr1 = high[1:] - low[1:]
        tr2 = np.abs(high[1:] - close[:-1])
        tr3 = np.abs(low[1:] - close[:-1])
        tr[1:] = np.maximum(tr1, np.maximum(tr2, tr3))

        # Use expanding mean for warm-up, rolling mean once warmed up
        for i in range(n):
            if i < self.atr_period:
                atr[i] = float(np.mean(tr[: i + 1]))
            else:
                atr[i] = float(np.mean(tr[i - self.atr_period + 1 : i + 1]))

        return atr

    def detect_fractals(self, h4_table: pa.Table) -> list[FractalLevel]:
        """Detect all raw Williams fractals from H4 table with exact confirmation timestamps."""
        n = h4_table.num_rows
        if n < 5:
            return []

        timestamps: list[datetime] = h4_table["timestamp"].to_pylist()
        high = np.asarray(h4_table["high"].to_numpy(), dtype=np.float64)
        low = np.asarray(h4_table["low"].to_numpy(), dtype=np.float64)
        close = np.asarray(h4_table["close"].to_numpy(), dtype=np.float64)

        atr_series = self.compute_atr(high, low, close)

        fractals: list[FractalLevel] = []
        level_counter = 0

        # Fractal centered at bar t requires t-2, t-1, t, t+1, t+2
        # Therefore t ranges from 2 to n - 3
        for t in range(2, n - 2):
            t_form = timestamps[t]
            t_conf_bar = t + 2
            # Confirmation occurs when bar t+2 CLOSES
            t_conf_time = timestamps[t_conf_bar] + self.bar_duration
            t_expiry_bar = t + self.expiry_bars
            atr_at_conf = float(atr_series[t_conf_bar]) if not np.isnan(atr_series[t_conf_bar]) else 0.0

            # Strict 5-bar High Fractal
            if (
                high[t] > high[t - 2]
                and high[t] > high[t - 1]
                and high[t] > high[t + 1]
                and high[t] > high[t + 2]
            ):
                level_counter += 1
                fractals.append(
                    FractalLevel(
                        level_id=f"LVL_H_{level_counter:05d}",
                        level_type=LevelType.HIGH,
                        price=float(high[t]),
                        bar_index=t,
                        formation_time=t_form,
                        confirmation_bar_index=t_conf_bar,
                        confirmation_time=t_conf_time,
                        expiry_bar_index=t_expiry_bar,
                        state=LevelState.CANDIDATE,
                        atr_h4=atr_at_conf,
                    )
                )

            # Strict 5-bar Low Fractal
            if (
                low[t] < low[t - 2]
                and low[t] < low[t - 1]
                and low[t] < low[t + 1]
                and low[t] < low[t + 2]
            ):
                level_counter += 1
                fractals.append(
                    FractalLevel(
                        level_id=f"LVL_L_{level_counter:05d}",
                        level_type=LevelType.LOW,
                        price=float(low[t]),
                        bar_index=t,
                        formation_time=t_form,
                        confirmation_bar_index=t_conf_bar,
                        confirmation_time=t_conf_time,
                        expiry_bar_index=t_expiry_bar,
                        state=LevelState.CANDIDATE,
                        atr_h4=atr_at_conf,
                    )
                )

        return fractals

    def get_active_levels_at(
        self,
        current_time: datetime,
        all_fractals: list[FractalLevel],
        h4_timestamps: list[datetime],
    ) -> list[FractalLevel]:
        """Return the deduplicated, non-expired ACTIVE fractal levels as of current_time.

        Causal rules:
        - Only levels with confirmation_time <= current_time are eligible to be ACTIVE.
        - Level expires if the current H4 bar index >= level.expiry_bar_index.
        - Deduplication: When a newer confirmed level is within 0.5 * H4 ATR of an older level
          of the same type, the older level is DISCARDED and replaced by the newer level.
        - Levels currently SWEPT, MITIGATED, INVALIDATED, or DISCARDED are not returned as ACTIVE.
        """
        if not h4_timestamps or not all_fractals:
            return []

        # Determine the latest completed H4 bar index as of current_time via binary search
        h4_close_times = [ts + self.bar_duration for ts in h4_timestamps]
        latest_completed_h4_idx = bisect.bisect_right(h4_close_times, current_time) - 1
        if latest_completed_h4_idx < 0:
            return []

        # Process fractals confirmed chronologically up to current_time via binary search
        fractal_conf_times = [f.confirmation_time for f in all_fractals]
        num_confirmed = bisect.bisect_right(fractal_conf_times, current_time)
        confirmed_candidates = all_fractals[:num_confirmed]

        active_highs: list[FractalLevel] = []
        active_lows: list[FractalLevel] = []

        for lvl in confirmed_candidates:
            # Check if expired by bar index
            if latest_completed_h4_idx >= lvl.expiry_bar_index:
                lvl.state = LevelState.EXPIRED
                continue

            # Skip if already mitigated, invalidated, expired, or discarded
            if lvl.state in (LevelState.SWEPT, LevelState.MITIGATED, LevelState.INVALIDATED, LevelState.EXPIRED, LevelState.DISCARDED):
                continue

            target_list = active_highs if lvl.level_type == LevelType.HIGH else active_lows

            # Deduplication check against existing active levels in target_list
            threshold = self.dedup_atr_mult * lvl.atr_h4 if lvl.atr_h4 > 0 else 0.0

            for existing in target_list:
                if existing.state == LevelState.ACTIVE and abs(existing.price - lvl.price) <= threshold:
                    # Newer level replaces older level
                    existing.state = LevelState.DISCARDED

            # Transition from CANDIDATE to ACTIVE
            if lvl.state == LevelState.CANDIDATE:
                lvl.state = LevelState.ACTIVE

            target_list.append(lvl)

        active_levels = [
            lvl for lvl in (active_highs + active_lows)
            if lvl.state == LevelState.ACTIVE
        ]
        return active_levels
