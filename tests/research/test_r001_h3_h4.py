"""Unit tests for ATHENA R001 H3 and H4 Categorical Hypothesis Engines (Dry Run A).

Verifies H3 (Price Reversal Frequency) and H4 (Asian Range Breakout Frequency)
evaluation logic, firewall invariants (Asian breakout indicator forced to 0),
Cochran's Q omnibus test, post-hoc Holm-Bonferroni adjusted McNemar tests,
and insufficient data handling.
"""

from datetime import UTC, date, datetime

import numpy as np
import pytest

from athena.research.r001.hypotheses import (
    H3Engine,
    H3Result,
    H4Engine,
    H4Result,
    StatisticalResultStatus,
    compute_session_breakout,
    compute_session_reversal,
)
from athena.research.r001.models import (
    SessionObservation,
    SessionType,
)


def _make_sample_session(
    t_date: date,
    s_type: SessionType,
    open_p: float,
    high_p: float,
    low_p: float,
    close_p: float,
) -> SessionObservation:
    """Helper creating SessionObservation for testing."""
    return SessionObservation(
        trading_date=t_date,
        session_type=s_type,
        dataset_id="DS_TEST",
        symbol="XAUUSD",
        timeframe="5m",
        bars_count=96,
        start_time=datetime(2024, 1, 2, 0, 0, tzinfo=UTC),
        end_time=datetime(2024, 1, 2, 8, 0, tzinfo=UTC),
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        close_price=close_p,
    )


def test_compute_session_reversal() -> None:
    """Verify compute_session_reversal logic."""
    d = date(2024, 1, 2)
    # Reversal session: Range 10.0, Body 2.0 -> Ratio 0.20 < 0.50 -> True
    rev_sess = _make_sample_session(d, SessionType.ASIAN, 100.0, 105.0, 95.0, 102.0)
    assert compute_session_reversal(rev_sess) is True

    # Trending session: Range 10.0, Body 8.0 -> Ratio 0.80 >= 0.50 -> False
    trend_sess = _make_sample_session(d, SessionType.ASIAN, 100.0, 108.0, 98.0, 108.0)
    assert compute_session_reversal(trend_sess) is False

    # Zero range session -> False
    zero_sess = _make_sample_session(d, SessionType.ASIAN, 100.0, 100.0, 100.0, 100.0)
    assert compute_session_reversal(zero_sess) is False


def test_compute_session_breakout_firewall() -> None:
    """Verify compute_session_breakout enforces Asian range firewall invariant."""
    d = date(2024, 1, 2)
    asian_high = 105.0
    asian_low = 95.0

    # Asian session itself -> ALWAYS False (0)
    asian_sess = _make_sample_session(d, SessionType.ASIAN, 100.0, 110.0, 90.0, 110.0)
    assert compute_session_breakout(asian_sess, asian_high, asian_low) is False

    # London session breaching Asian high -> True
    london_breakout = _make_sample_session(d, SessionType.LONDON, 102.0, 108.0, 100.0, 107.0)
    assert compute_session_breakout(london_breakout, asian_high, asian_low) is True

    # London session inside Asian range -> False
    london_inside = _make_sample_session(d, SessionType.LONDON, 100.0, 104.0, 96.0, 101.0)
    assert compute_session_breakout(london_inside, asian_high, asian_low) is False


def test_h3_engine_valid_execution() -> None:
    """Test H3Engine evaluation on a controlled 12-day matrix with known reversal differences."""
    matrix = np.array(
        [
            [0, 1, 0],
            [1, 1, 0],
            [0, 1, 1],
            [0, 0, 1],
            [1, 0, 1],
            [0, 1, 1],
            [1, 1, 0],
            [0, 0, 1],
            [0, 1, 0],
            [0, 0, 1],
            [0, 1, 1],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )

    res = H3Engine.evaluate_matrix(matrix, dataset_id="DS_H3_TEST", symbol="XAUUSD", timeframe="5m")
    assert isinstance(res, H3Result)
    assert res.status == StatisticalResultStatus.VALID
    assert res.matched_days_count == 12
    assert res.degrees_of_freedom == 2
    assert res.omnibus_statistic == pytest.approx(3.5, abs=1e-4)
    assert len(res.pairwise_results) == 3


def test_h4_engine_valid_execution_and_firewall() -> None:
    """Test H4Engine evaluation enforcing Asian breakout column = 0 invariant and df=1 (London vs NY)."""
    matrix = np.array(
        [
            [1, 1, 0],
            [1, 1, 1],
            [1, 0, 1],
            [1, 1, 0],
            [1, 1, 1],
        ],
        dtype=np.float64,
    )

    res = H4Engine.evaluate_matrix(matrix, dataset_id="DS_H4_TEST", symbol="EURUSD", timeframe="15m")
    assert isinstance(res, H4Result)
    assert res.status == StatisticalResultStatus.VALID
    assert res.matched_days_count == 5
    assert res.degrees_of_freedom == 1  # London vs NY comparison
    assert res.session_breakout_rates["Asian"] == 0.0


def test_h3_h4_engine_insufficient_data() -> None:
    """Insufficient matched trading days (N < 2) returns INSUFFICIENT_DATA status."""
    matrix = np.array([[0, 1, 0]], dtype=np.float64)

    res_h3 = H3Engine.evaluate_matrix(matrix)
    assert res_h3.status == StatisticalResultStatus.INSUFFICIENT_DATA

    res_h4 = H4Engine.evaluate_matrix(matrix)
    assert res_h4.status == StatisticalResultStatus.INSUFFICIENT_DATA
