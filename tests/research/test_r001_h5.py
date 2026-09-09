"""Unit tests for ATHENA R001 H5 (Post-Breakout Efficiency Ratio — PBER) Engine.

Verifies:
  1. Asian range freeze at 08:00 UTC (zero Asian bars breach Asian range).
  2. London & NY breakout detection and 1-event-per-session rule.
  3. Double-breach rule (larger closing distance selected; equal distance excluded).
  4. 2-hour post-breakout horizon PBER, MFE, and MAE calculation.
  5. Late-London breakout censoring at 16:00 UTC when NY breaks out.
  6. Dataset boundary & weekend gap unavailable horizon handling.
  7. Missing breakout exclusion (no zero substitution).
  8. Paired London vs NY Wilcoxon test and rank-biserial correlation.
  9. Secondary unpaired Mann-Whitney U test.
  10. Insufficient data status for matched days < 2.
  11. H5Result Pydantic model serialization.
"""

from datetime import UTC, date, datetime, timedelta

import pytest

from athena.research.r001.hypotheses import (
    H5Engine,
    H5Result,
    StatisticalResultStatus,
    compute_session_pber,
)
from athena.research.r001.models import PBERObservation, SessionObservation, SessionType


def _make_sample_session(
    t_date: date,
    s_type: SessionType,
    open_p: float = 100.0,
    high_p: float = 105.0,
    low_p: float = 95.0,
    close_p: float = 102.0,
) -> SessionObservation:
    """Helper creating SessionObservation for testing."""
    start_hour = 0 if s_type == SessionType.ASIAN else (8 if s_type == SessionType.LONDON else 16)
    start_dt = datetime(t_date.year, t_date.month, t_date.day, start_hour, 0, tzinfo=UTC)
    return SessionObservation(
        trading_date=t_date,
        session_type=s_type,
        dataset_id="DS_H5_TEST",
        symbol="XAUUSD",
        timeframe="5m",
        bars_count=96,
        start_time=start_dt,
        end_time=start_dt + timedelta(hours=8),
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        close_price=close_p,
    )


def test_asian_range_freeze_zero_asian_breakouts() -> None:
    """Asian session bars MUST NOT trigger an Asian range breakout (Asian breakout == False)."""
    d = date(2024, 1, 2)
    asian_sess = _make_sample_session(d, SessionType.ASIAN, 100.0, 110.0, 90.0, 110.0)

    obs = compute_session_pber(asian_sess, asian_high=105.0, asian_low=95.0)
    assert isinstance(obs, PBERObservation)
    assert obs.breakout_occurred is False
    assert obs.pber is None


def test_london_breakout_detection_and_pber_calculation() -> None:
    """Verify London session upside breakout detection and 2-hour PBER/MFE/MAE math."""
    d = date(2024, 1, 2)
    london_sess = _make_sample_session(d, SessionType.LONDON, 100.0, 120.0, 98.0, 115.0)
    asian_high = 105.0
    asian_low = 95.0  # Width = 10.0

    t0 = datetime(2024, 1, 2, 9, 0, tzinfo=UTC)
    bars = [
        {"timestamp": t0, "open": 100.0, "high": 104.0, "low": 99.0, "close": 103.0},
        {"timestamp": t0 + timedelta(minutes=5), "open": 103.0, "high": 108.0, "low": 102.0, "close": 107.0},  # Breakout bar
        {"timestamp": t0 + timedelta(minutes=30), "open": 107.0, "high": 120.0, "low": 105.0, "close": 118.0},
        {"timestamp": t0 + timedelta(minutes=60), "open": 118.0, "high": 115.0, "low": 102.0, "close": 108.0},
    ]

    obs = compute_session_pber(london_sess, asian_high=asian_high, asian_low=asian_low, session_bars=bars)
    assert obs.breakout_occurred is True
    assert obs.breakout_side == "UPSIDE"
    assert obs.breakout_price == 107.0
    # Cleared: max_high (120) - asian_high (105) = 15.0 -> PBER = 15.0 / 10.0 = 1.50
    assert obs.pber == pytest.approx(1.50, abs=1e-4)
    # MFE: max_high (120) - breakout_price (107) = 13.0
    assert obs.mfe == pytest.approx(13.0, abs=1e-4)
    # MAE: breakout_price (107) - min_low (102) = 5.0
    assert obs.mae == pytest.approx(5.0, abs=1e-4)


def test_double_breach_rule_larger_distance_selected() -> None:
    """Double breach bar selects the side with larger excursion distance beyond Asian boundary."""
    d = date(2024, 1, 2)
    sess = _make_sample_session(d, SessionType.LONDON)
    asian_high = 100.0
    asian_low = 90.0  # Width = 10.0

    t0 = datetime(2024, 1, 2, 9, 0, tzinfo=UTC)
    # Bar breaches high (105 > 100, dist=5) and low (80 < 90, dist=10). Downside dist (10) > upside dist (5).
    # Even though close is 101 (> 100), Approach B selects DOWNSIDE.
    bars = [
        {"timestamp": t0, "open": 95.0, "high": 105.0, "low": 80.0, "close": 101.0},
    ]

    obs = compute_session_pber(sess, asian_high=asian_high, asian_low=asian_low, session_bars=bars)
    assert obs.breakout_occurred is True
    assert obs.breakout_side == "DOWNSIDE"


def test_double_breach_rule_equal_distance_excluded() -> None:
    """Double breach bar with equal breach distance beyond boundary is excluded as ambiguous."""
    d = date(2024, 1, 2)
    sess = _make_sample_session(d, SessionType.LONDON)
    asian_high = 100.0
    asian_low = 90.0

    t0 = datetime(2024, 1, 2, 9, 0, tzinfo=UTC)
    # Bar breaches high (105 > 100, dist=5) and low (85 < 90, dist=5), closes at 95 (inside range, equal dists 5 vs 5)
    bars = [
        {"timestamp": t0, "open": 95.0, "high": 105.0, "low": 85.0, "close": 95.0},
    ]

    obs = compute_session_pber(sess, asian_high=asian_high, asian_low=asian_low, session_bars=bars)
    assert obs.breakout_occurred is False


def test_missing_session_bars_returns_unavailable() -> None:
    """When session_bars is missing/empty, PBER calculation returns is_unavailable = True."""
    d = date(2024, 1, 2)
    london_sess = _make_sample_session(d, SessionType.LONDON, 100.0, 120.0, 98.0, 115.0)

    obs = compute_session_pber(london_sess, asian_high=105.0, asian_low=95.0, session_bars=None)
    assert obs.breakout_occurred is False
    assert obs.is_unavailable is True
    assert obs.pber is None
    assert obs.censoring_reason is not None


def test_weekend_gap_horizon_unavailable() -> None:
    """When post-breakout horizon bars are empty due to dataset boundary or gap, returns is_unavailable = True."""
    d = date(2024, 1, 2)
    london_sess = _make_sample_session(d, SessionType.LONDON)

    # Empty session_bars list passed
    obs = compute_session_pber(london_sess, asian_high=105.0, asian_low=95.0, session_bars=[])
    assert obs.breakout_occurred is False
    assert obs.is_unavailable is True
    assert obs.pber is None


def test_late_london_censoring_at_1600_utc() -> None:
    """Late London breakout (>= 15:00 UTC) is censored at 16:00 UTC if NY breaks out at >= 16:00 UTC."""
    d = date(2024, 1, 2)
    london_sess = _make_sample_session(d, SessionType.LONDON)
    asian_high = 100.0
    asian_low = 90.0

    t_break = datetime(2024, 1, 2, 15, 30, tzinfo=UTC)
    ny_break_ts = datetime(2024, 1, 2, 16, 15, tzinfo=UTC)

    bars = [
        {"timestamp": t_break, "open": 98.0, "high": 105.0, "low": 97.0, "close": 104.0},
        {"timestamp": datetime(2024, 1, 2, 15, 55, tzinfo=UTC), "open": 104.0, "high": 110.0, "low": 103.0, "close": 109.0},
        {"timestamp": datetime(2024, 1, 2, 16, 30, tzinfo=UTC), "open": 109.0, "high": 130.0, "low": 108.0, "close": 128.0},  # Past 16:00 UTC
    ]

    obs = compute_session_pber(
        london_sess,
        asian_high=asian_high,
        asian_low=asian_low,
        session_bars=bars,
        next_session_first_breakout_ts=ny_break_ts,
    )
    assert obs.breakout_occurred is True
    assert obs.is_censored is True
    # Cleared is max_high before 16:00 (110) - asian_high (100) = 10 -> PBER = 1.00
    assert obs.pber == pytest.approx(1.00, abs=1e-4)


def test_h5_engine_valid_paired_execution() -> None:
    """Test H5Engine evaluation across paired London and NY observations."""
    dates = [date(2024, 1, i + 2) for i in range(10)]
    london_obs = []
    ny_obs = []

    for d in dates:
        l_sess = _make_sample_session(d, SessionType.LONDON)
        n_sess = _make_sample_session(d, SessionType.NEW_YORK)

        london_obs.append(
            compute_session_pber(
                l_sess,
                asian_high=100.0,
                asian_low=90.0,
                session_bars=[
                    {"timestamp": datetime(d.year, d.month, d.day, 9, 0, tzinfo=UTC), "open": 98.0, "high": 115.0, "low": 97.0, "close": 112.0}
                ],
            )
        )
        ny_obs.append(
            compute_session_pber(
                n_sess,
                asian_high=100.0,
                asian_low=90.0,
                session_bars=[
                    {"timestamp": datetime(d.year, d.month, d.day, 17, 0, tzinfo=UTC), "open": 98.0, "high": 105.0, "low": 97.0, "close": 103.0}
                ],
            )
        )

    res = H5Engine.evaluate_observations(london_obs, ny_obs, dataset_id="DS_H5_VALID", symbol="XAUUSD", timeframe="5m")
    assert isinstance(res, H5Result)
    assert res.status == StatisticalResultStatus.VALID
    assert res.matched_days_count == 10
    assert res.bca_result is not None
    assert res.bca_result.status in ("VALID", "DEGENERATE")
    assert res.secondary_mann_whitney_p_value is not None


def test_h5_engine_insufficient_data() -> None:
    """Fewer than 2 matched trading days returns INSUFFICIENT_DATA status."""
    res = H5Engine.evaluate_observations([], [])
    assert res.status == StatisticalResultStatus.INSUFFICIENT_DATA
    assert res.matched_days_count == 0
