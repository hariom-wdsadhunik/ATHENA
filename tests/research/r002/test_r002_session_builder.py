"""Unit tests for ATHENA R002 SessionBuilder and Completeness Filtering (D-R002-14)."""

from datetime import datetime

import pyarrow as pa
import pytest

from athena.research.r002.session_builder import (
    R002SessionBuilder,
    get_expected_session_bars,
)


def create_synthetic_table(
    timestamps: list[datetime],
    open_p: float = 1.0500,
    high_p: float = 1.0550,
    low_p: float = 1.0450,
    close_p: float = 1.0520,
) -> pa.Table:
    """Create a minimal PyArrow table for session testing."""
    n = len(timestamps)
    return pa.table({
        "timestamp": pa.array(timestamps),
        "open": pa.array([open_p] * n, type=pa.float64()),
        "high": pa.array([high_p] * n, type=pa.float64()),
        "low": pa.array([low_p] * n, type=pa.float64()),
        "close": pa.array([close_p] * n, type=pa.float64()),
    })


def test_expected_bars_calculation():
    """Verify expected bars calculation across standard timeframes."""
    assert get_expected_session_bars("1m") == 480
    assert get_expected_session_bars("5m") == 96
    assert get_expected_session_bars("15m") == 32
    assert get_expected_session_bars("1h") == 8
    assert get_expected_session_bars("4h") == 2


def test_80_percent_completeness_drop():
    """Verify that days missing >= 20% of expected bars in any session are dropped (D-R002-14)."""
    # 1H timeframe: 8 bars per session. 80% threshold requires >= 7 bars (ceil(8*0.8) = 7).
    # Construct a Wednesday (weekday=2)
    # Asian: 8 bars (00:00 - 07:00)
    # London: only 5 bars (missing 3 bars, coverage = 5/8 = 62.5% < 80%)
    # NY: 8 bars (16:00 - 23:00)
    ts = []
    # Asian
    for h in range(8):
        ts.append(datetime(2025, 1, 15, h, 0, 0))
    # London (only 5 bars)
    for h in range(8, 13):
        ts.append(datetime(2025, 1, 15, h, 0, 0))
    # NY (8 bars)
    for h in range(16, 24):
        ts.append(datetime(2025, 1, 15, h, 0, 0))

    tbl = create_synthetic_table(ts)
    triplets, raw_days, dropped_days = R002SessionBuilder.build_matched_triplets_from_table(
        tbl, timeframe="1h", completeness_threshold=0.80
    )

    assert raw_days == 1
    assert dropped_days == 1
    assert len(triplets) == 0  # Dropped due to London having only 5/8 bars


def test_full_completeness_retention():
    """Verify that days meeting >= 80% expected bars in all sessions are retained."""
    # 1H timeframe: Asian (8 bars), London (7 bars, 7/8 = 87.5% >= 80%), NY (8 bars)
    ts = []
    # Asian
    for h in range(8):
        ts.append(datetime(2025, 1, 15, h, 0, 0))
    # London (7 bars)
    for h in range(8, 15):
        ts.append(datetime(2025, 1, 15, h, 0, 0))
    # NY (8 bars)
    for h in range(16, 24):
        ts.append(datetime(2025, 1, 15, h, 0, 0))

    tbl = create_synthetic_table(ts, open_p=100.0, high_p=102.0, low_p=98.0, close_p=101.0)
    triplets, raw_days, dropped_days = R002SessionBuilder.build_matched_triplets_from_table(
        tbl, timeframe="1h", completeness_threshold=0.80
    )

    assert raw_days == 1
    assert dropped_days == 0
    assert len(triplets) == 1
    trip = triplets[0]
    expected_nsr = (102.0 - 98.0) / 100.0
    assert pytest.approx(trip.asian_nsr) == expected_nsr
    assert pytest.approx(trip.london_nsr) == expected_nsr
    assert pytest.approx(trip.ny_nsr) == expected_nsr


def test_missing_session_complete_block_drop():
    """Verify that if an entire session is missing, the entire daily block is dropped."""
    # Wednesday with Asian and London, but zero NY bars
    ts = []
    for h in range(16):
        ts.append(datetime(2025, 1, 15, h, 0, 0))

    tbl = create_synthetic_table(ts)
    triplets, raw_days, dropped_days = R002SessionBuilder.build_matched_triplets_from_table(
        tbl, timeframe="1h", completeness_threshold=0.80
    )
    assert raw_days == 1
    assert dropped_days == 1
    assert len(triplets) == 0


def test_weekend_filtering():
    """Verify Saturday and Sunday data are filtered out."""
    # Saturday 2025-01-18
    ts = [datetime(2025, 1, 18, h, 0, 0) for h in range(24)]
    tbl = create_synthetic_table(ts)
    triplets, raw_days, dropped_days = R002SessionBuilder.build_matched_triplets_from_table(
        tbl, timeframe="1h", filter_weekends=True
    )
    assert raw_days == 0
    assert len(triplets) == 0
