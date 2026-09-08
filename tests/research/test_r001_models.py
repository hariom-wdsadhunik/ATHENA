"""Unit tests for ATHENA R001 domain models and data availability/coverage state representation.

Tests Pydantic model constraints, immutability, timeframe-aware coverage, SessionState,
TradingDayBlock properties across M1, M5, M15, 1H, and 4H resolutions, and the explicit
firewall separating Phase 1 Data Availability from later Hypothesis Sufficiency.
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
    SessionState,
    SessionType,
    SessionWindow,
    TradingDayBlock,
    get_expected_session_bars,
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


def test_expected_session_bar_calculations() -> None:
    """Verify theoretical expected nominal bar counts for an 8-hour UTC session."""
    assert get_expected_session_bars("1m") == 480
    assert get_expected_session_bars("5m") == 96
    assert get_expected_session_bars("15m") == 32
    assert get_expected_session_bars("1h") == 8
    assert get_expected_session_bars("4h") == 2


@pytest.mark.parametrize(
    ("timeframe", "nominal_bars"),
    [
        ("1m", 480),
        ("5m", 96),
        ("15m", 32),
        ("1h", 8),
        ("4h", 2),
    ],
)
def test_timeframe_data_availability_representation(timeframe: str, nominal_bars: int) -> None:
    """Verify data availability and full coverage across M1, M5, M15, 1H, and 4H timeframes."""
    d = date(2024, 1, 15)
    dt_start = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 15, 7, 59, tzinfo=UTC)

    asian = SessionObservation(
        trading_date=d,
        session_type=SessionType.ASIAN,
        dataset_id="DS_TEST",
        symbol="EURUSD",
        timeframe=timeframe,
        bars_count=nominal_bars,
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

    assert asian.state == SessionState.PRESENT
    assert asian.is_present is True
    assert asian.has_full_coverage is True
    assert asian.coverage_ratio == 1.0

    assert block.has_all_sessions is True
    assert block.has_full_coverage is True
    assert block.is_complete is True
    assert block.is_partial is False
    assert block.is_missing is False


def test_4h_session_two_bars_preserved() -> None:
    """Explicitly verify that a 4H session with 2 observations is preserved as full coverage and NOT rejected."""
    d = date(2024, 1, 15)
    dt_start = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 15, 7, 59, tzinfo=UTC)

    session_4h = SessionObservation(
        trading_date=d,
        session_type=SessionType.ASIAN,
        dataset_id="DS_4H_TEST",
        symbol="EURUSD",
        timeframe="4h",
        bars_count=2,  # Nominal 4H observations in 8h window
        start_time=dt_start,
        end_time=dt_end,
        open_price=1.10,
        high_price=1.11,
        low_price=1.09,
        close_price=1.105,
    )

    assert session_4h.bars_count == 2
    assert session_4h.expected_bars == 2
    assert session_4h.coverage_ratio == 1.0
    assert session_4h.is_present is True
    assert session_4h.has_full_coverage is True
    assert session_4h.state == SessionState.PRESENT


def test_hypothesis_sufficiency_firewall() -> None:
    """IMPORTANT NEGATIVE TEST:

    Verify that a session with partial/sparse observations (e.g. 1 bar or low count)
    is NOT rejected by the Phase 1 Data Availability model.

    Establishes the architectural boundary:
      - Phase 1: Represents Data Availability / Coverage (is_present == True, coverage_ratio).
      - Later Phases: Determine Hypothesis-Specific Sufficiency.
    """
    d = date(2024, 1, 15)
    dt_start = datetime(2024, 1, 15, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 15, 0, 1, tzinfo=UTC)

    # Boundary session with only 1 observed M1 bar (out of 480 nominal)
    sparse_session = SessionObservation(
        trading_date=d,
        session_type=SessionType.ASIAN,
        dataset_id="DS_BOUND",
        symbol="EURUSD",
        timeframe="1m",
        bars_count=1,
        start_time=dt_start,
        end_time=dt_end,
        open_price=1.10,
        high_price=1.10,
        low_price=1.10,
        close_price=1.10,
    )

    # Phase 1 Data Availability Model MUST preserve it as present data:
    assert sparse_session.is_present is True
    assert sparse_session.state == SessionState.PRESENT
    assert sparse_session.has_partial_coverage is True
    assert sparse_session.has_full_coverage is False
    assert sparse_session.coverage_ratio == round(1 / 480, 4)

    # TradingDayBlock incorporates the sparse session without raising errors or rejecting the day:
    block = TradingDayBlock(trading_date=d, asian=sparse_session)
    assert block.is_missing is False
    assert block.is_partial is True
    assert block.asian is not None
    assert block.asian.bars_count == 1


def test_trading_day_block_properties() -> None:
    """Verify TradingDayBlock complete, partial, and missing property states."""
    d = date(2024, 1, 1)

    # 1. Missing day
    empty_block = TradingDayBlock(trading_date=d)
    assert empty_block.is_missing is True
    assert empty_block.is_complete is False
    assert empty_block.is_partial is False
    assert empty_block.has_all_sessions is False

    # Create dummy observations
    dt_start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    dt_end = datetime(2024, 1, 1, 7, 59, tzinfo=UTC)

    asian_obs = SessionObservation(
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

    london_obs = SessionObservation(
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

    ny_obs = SessionObservation(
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

    # 2. Partial day (only Asian session present)
    partial_block = TradingDayBlock(trading_date=d, asian=asian_obs)
    assert partial_block.is_missing is False
    assert partial_block.is_partial is True
    assert partial_block.is_complete is False
    assert partial_block.has_all_sessions is False

    # 3. Complete day (all 3 sessions present)
    complete_block = TradingDayBlock(trading_date=d, asian=asian_obs, london=london_obs, new_york=ny_obs)
    assert complete_block.is_complete is True
    assert complete_block.has_all_sessions is True
    assert complete_block.has_full_coverage is True
    assert complete_block.is_partial is False
    assert complete_block.is_missing is False
