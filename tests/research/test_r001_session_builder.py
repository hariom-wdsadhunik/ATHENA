"""Unit tests for ATHENA R001 UTC Session Builder and Trading-Day Block Assembler.

Tests boundary determinism, UTC timezone classification, weekend filtering, complete/partial
day block construction, vectorization regression equivalence, DST immunity, and future-data leakage invariants.
"""

from datetime import UTC, date, datetime, timedelta

import pyarrow as pa

from athena.research.r001.models import SessionType
from athena.research.r001.session_builder import SessionBuilder


def test_classify_timestamp_boundaries() -> None:
    """Verify exact deterministic UTC boundary timestamp classification rules."""
    # 1. Asian window: 00:00:00 <= t < 08:00:00 UTC
    dt_asian_start = datetime(2024, 1, 15, 0, 0, 0, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_asian_start)
    assert d == date(2024, 1, 15)
    assert st == SessionType.ASIAN

    dt_asian_end = datetime(2024, 1, 15, 7, 59, 59, 999000, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_asian_end)
    assert d == date(2024, 1, 15)
    assert st == SessionType.ASIAN

    # 2. London window: 08:00:00 <= t < 16:00:00 UTC
    dt_london_start = datetime(2024, 1, 15, 8, 0, 0, 0, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_london_start)
    assert d == date(2024, 1, 15)
    assert st == SessionType.LONDON

    dt_london_end = datetime(2024, 1, 15, 15, 59, 59, 999000, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_london_end)
    assert d == date(2024, 1, 15)
    assert st == SessionType.LONDON

    # 3. New York window: 16:00:00 <= t < 24:00:00 UTC
    dt_ny_start = datetime(2024, 1, 15, 16, 0, 0, 0, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_ny_start)
    assert d == date(2024, 1, 15)
    assert st == SessionType.NEW_YORK

    dt_ny_end = datetime(2024, 1, 15, 23, 59, 59, 999000, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_ny_end)
    assert d == date(2024, 1, 15)
    assert st == SessionType.NEW_YORK

    # 4. Next UTC day start: 00:00:00
    dt_next_day = datetime(2024, 1, 16, 0, 0, 0, 0, tzinfo=UTC)
    d, st = SessionBuilder.classify_timestamp(dt_next_day)
    assert d == date(2024, 1, 16)
    assert st == SessionType.ASIAN


def test_build_session_observations_and_blocks() -> None:
    """Verify PyArrow Table partitioning into session observations and daily blocks."""
    # 2024-01-15 is a Monday
    start_dt = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    num_bars = 1440  # Exactly 1 full day of 1m bars (480 Asian, 480 London, 480 NY)

    timestamps = [start_dt + timedelta(minutes=i) for i in range(num_bars)]
    ts_array = pa.array(timestamps, type=pa.timestamp("ns", tz="UTC"))
    opens = pa.array([1.1000] * num_bars, type=pa.float64())
    highs = pa.array([1.1050] * num_bars, type=pa.float64())
    lows = pa.array([1.0950] * num_bars, type=pa.float64())
    closes = pa.array([1.1020] * num_bars, type=pa.float64())
    vols = pa.array([100.0] * num_bars, type=pa.float64())

    table = pa.Table.from_pydict({
        "timestamp": ts_array,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": vols,
    })

    obs_list = SessionBuilder.build_session_observations(table, dataset_id="DS_TEST", symbol="EURUSD")
    assert len(obs_list) == 3

    asian_obs = obs_list[0]
    london_obs = obs_list[1]
    ny_obs = obs_list[2]

    assert asian_obs.session_type == SessionType.ASIAN
    assert asian_obs.bars_count == 480
    assert london_obs.session_type == SessionType.LONDON
    assert london_obs.bars_count == 480
    assert ny_obs.session_type == SessionType.NEW_YORK
    assert ny_obs.bars_count == 480

    blocks = SessionBuilder.build_trading_day_blocks(obs_list)
    assert len(blocks) == 1
    block = blocks[0]
    assert block.trading_date == date(2024, 1, 15)
    assert block.is_complete is True


def test_weekend_filtering() -> None:
    """Verify Saturday and Sunday observations are filtered from trading day blocks."""
    # 2024-01-20 is a Saturday
    start_dt = datetime(2024, 1, 20, 0, 0, tzinfo=UTC)
    num_bars = 480

    timestamps = [start_dt + timedelta(minutes=i) for i in range(num_bars)]
    ts_array = pa.array(timestamps, type=pa.timestamp("ns", tz="UTC"))
    table = pa.Table.from_pydict({
        "timestamp": ts_array,
        "open": pa.array([1.10] * num_bars),
        "high": pa.array([1.11] * num_bars),
        "low": pa.array([1.09] * num_bars),
        "close": pa.array([1.105] * num_bars),
        "volume": pa.array([10.0] * num_bars),
    })

    obs_list = SessionBuilder.build_session_observations(table, dataset_id="DS_TEST", symbol="EURUSD")
    assert len(obs_list) == 1
    assert obs_list[0].trading_date.weekday() == 5  # Saturday

    blocks = SessionBuilder.build_trading_day_blocks(obs_list, filter_weekends=True)
    assert len(blocks) == 0


def test_deterministic_repeated_execution() -> None:
    """Verify SessionBuilder produces identical outputs when executed repeatedly on same input."""
    start_dt = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    num_bars = 960
    timestamps = [start_dt + timedelta(minutes=i) for i in range(num_bars)]
    table = pa.Table.from_pydict({
        "timestamp": pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
        "open": pa.array([1.10] * num_bars),
        "high": pa.array([1.11] * num_bars),
        "low": pa.array([1.09] * num_bars),
        "close": pa.array([1.105] * num_bars),
        "volume": pa.array([10.0] * num_bars),
    })

    run1 = SessionBuilder.build_blocks_from_table(table, dataset_id="DS_TEST")
    run2 = SessionBuilder.build_blocks_from_table(table, dataset_id="DS_TEST")

    assert run1 == run2


def test_session_builder_vectorization_regression_equivalence() -> None:
    """Regression Test: Vectorized int64 epoch day math matches scalar classify_timestamp 100%."""
    # Create multi-day sequence spanning session transitions
    start_dt = datetime(2024, 3, 10, 0, 0, tzinfo=UTC)
    timestamps = [start_dt + timedelta(minutes=i * 17) for i in range(500)]
    ts_array = pa.array(timestamps, type=pa.timestamp("ns", tz="UTC"))
    table = pa.Table.from_pydict({
        "timestamp": ts_array,
        "open": pa.array([1.0] * 500),
        "high": pa.array([1.1] * 500),
        "low": pa.array([0.9] * 500),
        "close": pa.array([1.05] * 500),
        "volume": pa.array([1.0] * 500),
    })

    obs_list = SessionBuilder.build_session_observations(table, dataset_id="DS_TEST")

    # Assert scalar classification for every timestamp in every observation matches
    for obs in obs_list:
        start_d, start_st = SessionBuilder.classify_timestamp(obs.start_time)
        end_d, end_st = SessionBuilder.classify_timestamp(obs.end_time)

        assert start_d == obs.trading_date
        assert start_st == obs.session_type
        assert end_d == obs.trading_date
        assert end_st == obs.session_type


def test_no_dst_or_timezone_shift_introduced() -> None:
    """Regression Test: Fixed 8-hour UTC session windows remain unshifted across DST dates."""
    # March DST transition date: 2024-03-31
    start_dt = datetime(2024, 3, 31, 0, 0, tzinfo=UTC)
    timestamps = [start_dt + timedelta(hours=i) for i in range(24)]
    table = pa.Table.from_pydict({
        "timestamp": pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
        "open": pa.array([1.0] * 24),
        "high": pa.array([1.1] * 24),
        "low": pa.array([0.9] * 24),
        "close": pa.array([1.05] * 24),
        "volume": pa.array([1.0] * 24),
    })

    obs = SessionBuilder.build_session_observations(table, dataset_id="DS_DST_TEST")
    assert len(obs) == 3
    # Asian: 8 bars (00:00 to 07:00), London: 8 bars (08:00 to 15:00), NY: 8 bars (16:00 to 23:00)
    assert [o.bars_count for o in obs] == [8, 8, 8]
    assert [o.session_type for o in obs] == [SessionType.ASIAN, SessionType.LONDON, SessionType.NEW_YORK]


def test_no_future_data_leakage() -> None:
    """Regression Test: Session start/end timestamps and bar counts strictly enclose inside session window."""
    start_dt = datetime(2024, 5, 1, 0, 0, tzinfo=UTC)
    timestamps = [start_dt + timedelta(minutes=i) for i in range(1440)]
    table = pa.Table.from_pydict({
        "timestamp": pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
        "open": pa.array([1.0] * 1440),
        "high": pa.array([1.1] * 1440),
        "low": pa.array([0.9] * 1440),
        "close": pa.array([1.05] * 1440),
        "volume": pa.array([1.0] * 1440),
    })

    obs = SessionBuilder.build_session_observations(table, dataset_id="DS_LEAK_TEST")
    asian, london, ny = obs[0], obs[1], obs[2]

    # Asian strictly inside 00:00 - 08:00 UTC
    assert asian.start_time >= datetime(2024, 5, 1, 0, 0, 0, tzinfo=UTC)
    assert asian.end_time < datetime(2024, 5, 1, 8, 0, 0, tzinfo=UTC)

    # London strictly inside 08:00 - 16:00 UTC
    assert london.start_time >= datetime(2024, 5, 1, 8, 0, 0, tzinfo=UTC)
    assert london.end_time < datetime(2024, 5, 1, 16, 0, 0, tzinfo=UTC)

    # NY strictly inside 16:00 - 24:00 UTC
    assert ny.start_time >= datetime(2024, 5, 1, 16, 0, 0, tzinfo=UTC)
    assert ny.end_time < datetime(2024, 5, 2, 0, 0, 0, tzinfo=UTC)
