"""Unit tests for ATHENA R001 domain models and exceptions.

Tests Pydantic model constraints, immutability, timeframe-aware session completeness,
and TradingDayBlock properties across M1, M5, M15, 1H, and 4H resolutions.
"""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from athena.research.r001.models import (
    DatasetReference,
    R001DataValidationError,
    R001Error,
    R001SessionBuilderError,
    SessionObservation,
    SessionType,
    SessionWindow,
    TradingDayBlock,
    get_expected_session_bars,
    get_min_required_session_bars,
)


def test_r001_exceptions() -> None:
    """Verify custom exception hierarchy and context payloads."""
    err = R001DataValidationError("Validation failed", context={"key": "val"})
    assert isinstance(err, R001Error)
    assert err.message == "Validation failed"
    assert err.context == {"key": "val"}

    builder_err = R001SessionBuilderError("Builder error")
    assert isinstance(builder_err, R001Error)


def test_dataset_reference_model() -> None:
    """Verify DatasetReference immutable model instantiation and serialization."""
    ref = DatasetReference(
        dataset_id="DS_000001",
        symbol="EURUSD",
        timeframe="1m",
        sha256="a" * 64,
        rows=1000,
        start_timestamp="2024-01-01T00:00:00Z",
        end_timestamp="2024-01-01T23:59:00Z",
    )
    assert ref.dataset_id == "DS_000001"
    assert ref.symbol == "EURUSD"
    assert ref.sha256 == "a" * 64
    assert ref.to_dict()["rows"] == 1000

    # Immutability check
    with pytest.raises(ValidationError):
        ref.rows = 2000  # type: ignore[misc]


def test_session_window_model() -> None:
    """Verify SessionWindow model constraints."""
    dt1 = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    dt2 = datetime(2024, 1, 1, 8, 0, tzinfo=UTC)

    win = SessionWindow(
        session_type=SessionType.ASIAN,
        start_time=dt1,
        end_time=dt2,
        bars_count=480,
        open_price=1.1000,
        high_price=1.1050,
        low_price=1.0950,
        close_price=1.1020,
    )
    assert win.session_type == SessionType.ASIAN
    assert win.bars_count == 480
    assert win.high_price == 1.1050


def test_timeframe_bar_calculations() -> None:
    """Verify expected and min required bar counts across R001 timeframe matrix."""
    # 8-hour session = 28,800 seconds
    assert get_expected_session_bars("1m") == 480
    assert get_min_required_session_bars("1m") == 384

    assert get_expected_session_bars("5m") == 96
    assert get_min_required_session_bars("5m") == 76

    assert get_expected_session_bars("15m") == 32
    assert get_min_required_session_bars("15m") == 25

    assert get_expected_session_bars("1h") == 8
    assert get_min_required_session_bars("1h") == 6

    assert get_expected_session_bars("4h") == 2
    assert get_min_required_session_bars("4h") == 2


@pytest.mark.parametrize(
    ("timeframe", "nominal_bars", "valid_bars"),
    [
        ("1m", 480, 480),
        ("5m", 96, 96),
        ("15m", 32, 32),
        ("1h", 8, 8),
        ("4h", 2, 2),
    ],
)
def test_timeframe_aware_trading_day_completeness(timeframe: str, nominal_bars: int, valid_bars: int) -> None:
    """Verify valid higher-timeframe sessions (5m, 15m, 1h, 4h) are NOT rejected by an M1 threshold."""
    d = date(2024, 1, 15)
    dt_start = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 15, 7, 59, tzinfo=UTC)

    asian = SessionObservation(
        trading_date=d,
        session_type=SessionType.ASIAN,
        dataset_id="DS_TEST",
        symbol="EURUSD",
        timeframe=timeframe,
        bars_count=valid_bars,
        start_time=dt_start,
        end_time=dt_end,
        open_price=1.10,
        high_price=1.11,
        low_price=1.09,
        close_price=1.105,
    )
    london = asian.model_copy(update={"session_type": SessionType.LONDON})
    new_york = asian.model_copy(update={"session_type": SessionType.NEW_YORK})

    block = TradingDayBlock(trading_date=d, asian=asian, london=london, new_york=new_york)

    assert asian.is_complete is True
    assert block.is_complete is True
    assert block.is_partial is False
    assert block.is_missing is False


def test_trading_day_block_properties() -> None:
    """Verify TradingDayBlock complete, partial, and missing property states for M1."""
    d = date(2024, 1, 1)

    # 1. Missing day
    empty_block = TradingDayBlock(trading_date=d)
    assert empty_block.is_missing is True
    assert empty_block.is_complete is False
    assert empty_block.is_partial is False

    # Create dummy observations
    dt_start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 1, 7, 59, tzinfo=UTC)

    asian_full = SessionObservation(
        trading_date=d,
        session_type=SessionType.ASIAN,
        dataset_id="DS_000001",
        symbol="EURUSD",
        timeframe="1m",
        bars_count=480,
        start_time=dt_start,
        end_time=dt_end,
        open_price=1.10,
        high_price=1.11,
        low_price=1.09,
        close_price=1.105,
    )

    london_full = SessionObservation(
        trading_date=d,
        session_type=SessionType.LONDON,
        dataset_id="DS_000001",
        symbol="EURUSD",
        timeframe="1m",
        bars_count=480,
        start_time=dt_start.replace(hour=8),
        end_time=dt_end.replace(hour=15),
        open_price=1.105,
        high_price=1.12,
        low_price=1.10,
        close_price=1.115,
    )

    ny_full = SessionObservation(
        trading_date=d,
        session_type=SessionType.NEW_YORK,
        dataset_id="DS_000001",
        symbol="EURUSD",
        timeframe="1m",
        bars_count=480,
        start_time=dt_start.replace(hour=16),
        end_time=dt_end.replace(hour=23),
        open_price=1.115,
        high_price=1.125,
        low_price=1.11,
        close_price=1.12,
    )

    # 2. Partial day (only Asian session)
    partial_block = TradingDayBlock(trading_date=d, asian=asian_full)
    assert partial_block.is_missing is False
    assert partial_block.is_partial is True
    assert partial_block.is_complete is False

    # 3. Complete day
    complete_block = TradingDayBlock(trading_date=d, asian=asian_full, london=london_full, new_york=ny_full)
    assert complete_block.is_complete is True
    assert complete_block.is_partial is False
    assert complete_block.is_missing is False

    # 4. Incomplete due to low bar count (< min_required_bars in one session)
    asian_short = asian_full.model_copy(update={"bars_count": 100})
    short_block = TradingDayBlock(trading_date=d, asian=asian_short, london=london_full, new_york=ny_full)
    assert short_block.is_complete is False
    assert short_block.is_partial is True
