"""Sampling, bar aggregation, and session boundary subsampling machinery.

Provides:
1. Strict validation of chronological monotonicity and uniqueness (fail-closed, no silent sorting).
2. Clean separation of intrasession returns from intersession/overnight jumps.
3. Deterministic non-overlapping bar aggregation.
4. Deterministic shifted-grid subsampling without stochastic components.
"""

import math
from collections.abc import Sequence
from datetime import timedelta

import numpy as np

from athena.research.common.exceptions import (
    TimestampOrderError,
    UnsupportedScaleError,
)
from athena.research.common.scale.models import ScaleBar


def validate_chronological_bars(bars: Sequence[ScaleBar]) -> None:
    """Validate that bars are strictly chronologically ascending with no duplicate timestamps.

    Scientific Contract:
    - Never silently sort or deduplicate malformed research inputs.
    - If ordering or uniqueness is violated, raise TimestampOrderError immediately.
    """
    if len(bars) <= 1:
        return

    for i in range(1, len(bars)):
        prev_ts = bars[i - 1].timestamp
        curr_ts = bars[i].timestamp
        if curr_ts <= prev_ts:
            if curr_ts == prev_ts:
                raise TimestampOrderError(
                    f"Duplicate timestamp detected at index {i}: {curr_ts.isoformat()}"
                )
            raise TimestampOrderError(
                f"Non-chronological timestamp detected at index {i}: "
                f"curr={curr_ts.isoformat()} < prev={prev_ts.isoformat()}"
            )


def aggregate_bars(
    bars: Sequence[ScaleBar],
    target_scale_minutes: int,
    base_timeframe_minutes: int = 1,
) -> list[ScaleBar]:
    """Aggregate high-frequency bars into coarser non-overlapping scale bars.

    Args:
        bars: Chronological sequence of validated ScaleBar instances.
        target_scale_minutes: Target scale interval in minutes (Delta t).
        base_timeframe_minutes: Base bar interval in minutes (default: 1).

    Returns:
        List of aggregated ScaleBar instances.

    Raises:
        UnsupportedScaleError: If target scale cannot be represented as an integer multiple
            of the base timeframe.
    """
    if target_scale_minutes < base_timeframe_minutes:
        raise UnsupportedScaleError(
            f"Target scale ({target_scale_minutes}m) cannot be smaller than base timeframe "
            f"({base_timeframe_minutes}m)"
        )

    if target_scale_minutes % base_timeframe_minutes != 0:
        raise UnsupportedScaleError(
            f"Target scale ({target_scale_minutes}m) must be an exact integer multiple of "
            f"base timeframe ({base_timeframe_minutes}m)"
        )

    validate_chronological_bars(bars)

    if not bars:
        return []

    ratio = target_scale_minutes // base_timeframe_minutes
    if ratio == 1:
        return list(bars)

    aggregated: list[ScaleBar] = []
    bucket: list[ScaleBar] = []
    bucket_target_delta = timedelta(minutes=target_scale_minutes)

    for bar in bars:
        if not bucket:
            bucket.append(bar)
            continue

        # Check if current bar belongs to the current interval bucket
        elapsed = bar.timestamp - bucket[0].timestamp
        if elapsed < bucket_target_delta:
            bucket.append(bar)
        else:
            # Seal current bucket
            agg_bar = ScaleBar(
                timestamp=bucket[0].timestamp,
                open=bucket[0].open,
                high=max(b.high for b in bucket),
                low=min(b.low for b in bucket),
                close=bucket[-1].close,
                volume=sum(b.volume for b in bucket),
            )
            aggregated.append(agg_bar)
            bucket = [bar]

    if bucket:
        agg_bar = ScaleBar(
            timestamp=bucket[0].timestamp,
            open=bucket[0].open,
            high=max(b.high for b in bucket),
            low=min(b.low for b in bucket),
            close=bucket[-1].close,
            volume=sum(b.volume for b in bucket),
        )
        aggregated.append(agg_bar)

    return aggregated


def extract_intraday_returns(
    bars: Sequence[ScaleBar],
    scale_minutes: int,
    separate_sessions: bool = True,
    session_gap_minutes: int = 120,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Extract log returns with strict session-gap and missing-data boundary isolation.

    Scientific Contract:
    - Intersession / weekend / overnight jumps are never mixed into ordinary intrasession returns.
    - If bars are missing within a session (gap > 1.5 * scale_minutes), no return is computed across
      the gap; the gap is recorded as a missing return.
    - Returns are evaluated strictly as r_k = ln(C_k / C_{k-1}).

    Args:
        bars: Validated chronological sequence of ScaleBar instances.
        scale_minutes: Nominal interval between consecutive bars.
        separate_sessions: If True, isolates overnight / intersession returns.
        session_gap_minutes: Minimum gap in minutes to classify a break as intersession.

    Returns:
        tuple of (intraday_returns, intersession_returns, missing_return_count):
        - intraday_returns: 1D np.ndarray of float64 intrasession log returns.
        - intersession_returns: 1D np.ndarray of float64 intersession gap returns.
        - missing_return_count: Number of missing returns due to intraday gaps.
    """
    validate_chronological_bars(bars)

    if len(bars) < 2:
        return (
            np.empty(0, dtype=np.float64),
            np.empty(0, dtype=np.float64),
            0,
        )

    intraday: list[float] = []
    intersession: list[float] = []
    missing_count: int = 0

    nominal_gap = timedelta(minutes=scale_minutes)
    max_contiguous_gap = timedelta(minutes=int(scale_minutes * 1.5) + 1)
    session_gap_delta = timedelta(minutes=session_gap_minutes)

    for i in range(1, len(bars)):
        prev_bar = bars[i - 1]
        curr_bar = bars[i]
        dt = curr_bar.timestamp - prev_bar.timestamp

        # Check for intersession / overnight gap
        is_new_day = curr_bar.timestamp.date() != prev_bar.timestamp.date()
        is_large_gap = dt >= session_gap_delta

        if separate_sessions and (is_new_day or is_large_gap):
            # Intersession return
            gap_return = math.log(curr_bar.open / prev_bar.close)
            intersession.append(gap_return)
            continue

        # Intrasession check
        if dt <= max_contiguous_gap:
            # Contiguous return
            r = math.log(curr_bar.close / prev_bar.close)
            intraday.append(r)
        else:
            # Missing bars within session
            # Estimate how many returns were missed
            missed_intervals = max(1, int(round(dt.total_seconds() / nominal_gap.total_seconds())) - 1)
            missing_count += missed_intervals

    return (
        np.array(intraday, dtype=np.float64),
        np.array(intersession, dtype=np.float64),
        missing_count,
    )


def generate_shifted_subsamples(
    bars: Sequence[ScaleBar],
    subsample_factor: int,
) -> list[list[ScaleBar]]:
    """Generate deterministic shifted sub-grids for partition averaging.

    For subsample factor k (e.g., 5 for 5m from 1m bars), produces k non-overlapping
    grids: grid s takes bars [s::k] for s in range(k).

    Args:
        bars: Chronological sequence of ScaleBar.
        subsample_factor: Integer stride k >= 1.

    Returns:
        List of k lists of ScaleBar, each representing a deterministic shifted grid.

    Raises:
        ValueError: If subsample_factor < 1.
    """
    if subsample_factor < 1:
        raise ValueError(f"Subsample factor must be >= 1, got {subsample_factor}")

    validate_chronological_bars(bars)

    if subsample_factor == 1:
        return [list(bars)]

    return [list(bars[shift::subsample_factor]) for shift in range(subsample_factor)]
