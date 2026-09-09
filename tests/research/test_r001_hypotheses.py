"""Unit tests for ATHENA R001 Hypothesis Engines and Preflight Auditor (hypotheses.py).

Verifies execution of H1 (Volatility) and H2 (SDER) evaluation engines,
missing session exclusion rules, statistical status enums, and preflight auditing.
"""

from datetime import UTC, date, datetime

import pytest

from athena.research.r001.hypotheses import (
    H1Engine,
    H1Result,
    H2Engine,
    H2Result,
    R001PreflightAuditor,
    StatisticalResultStatus,
    compute_session_sder,
    compute_session_volatility,
)
from athena.research.r001.models import (
    SessionObservation,
    SessionType,
    TradingDayBlock,
)


def _make_obs(
    trading_date: date,
    session_type: SessionType,
    bars_count: int = 480,
    open_p: float = 1.1000,
    high_p: float = 1.1050,
    low_p: float = 1.0950,
    close_p: float = 1.1020,
) -> SessionObservation:
    """Helper creating controlled SessionObservation fixtures."""
    return SessionObservation(
        trading_date=trading_date,
        session_type=session_type,
        dataset_id="DS_TEST",
        symbol="EURUSD",
        timeframe="1m",
        bars_count=bars_count,
        start_time=datetime(trading_date.year, trading_date.month, trading_date.day, 0, 0, 0, tzinfo=UTC),
        end_time=datetime(trading_date.year, trading_date.month, trading_date.day, 7, 59, 59, tzinfo=UTC),
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        close_price=close_p,
    )


def test_compute_session_volatility_and_sder() -> None:
    """Verify metric calculations for range volatility and SDER."""
    obs = _make_obs(date(2024, 1, 8), SessionType.ASIAN, open_p=100.0, high_p=105.0, low_p=95.0, close_p=102.0)

    # Volatility = (105 - 95) / 100 = 0.10
    vol = compute_session_volatility(obs)
    assert pytest.approx(vol, abs=1e-6) == 0.10

    # SDER = |102 - 100| / (105 - 95) = 2 / 10 = 0.20
    sder = compute_session_sder(obs)
    assert pytest.approx(sder, abs=1e-6) == 0.20


def test_h1_engine_insufficient_data() -> None:
    """H1 Engine returns INSUFFICIENT_DATA status if fewer than 2 matched trading days exist."""
    blocks = [
        TradingDayBlock(
            trading_date=date(2024, 1, 8),
            asian=_make_obs(date(2024, 1, 8), SessionType.ASIAN),
            london=_make_obs(date(2024, 1, 8), SessionType.LONDON),
            new_york=None,  # Missing NY -> incomplete block
        )
    ]
    res = H1Engine.evaluate_blocks(blocks, dataset_id="DS_TEST", symbol="EURUSD", timeframe="1m")
    assert isinstance(res, H1Result)
    assert res.status == StatisticalResultStatus.INSUFFICIENT_DATA
    assert res.matched_days_count == 0
    assert res.excluded_days_count == 1
    assert res.missing_session_counts["New York"] == 1


def test_h1_engine_valid_execution() -> None:
    """H1 Engine evaluates 5 complete matched blocks with distinct session volatilities."""
    blocks = []
    # Create 5 trading days where NY > London > Asian in range
    for i in range(1, 6):
        d = date(2024, 1, 7 + i)
        asian = _make_obs(d, SessionType.ASIAN, open_p=1.1000, high_p=1.1020, low_p=1.0990, close_p=1.1010)  # range=0.0030
        london = _make_obs(d, SessionType.LONDON, open_p=1.1010, high_p=1.1060, low_p=1.1000, close_p=1.1050)  # range=0.0060
        ny = _make_obs(d, SessionType.NEW_YORK, open_p=1.1050, high_p=1.1150, low_p=1.1040, close_p=1.1120)  # range=0.0110

        block = TradingDayBlock(trading_date=d, asian=asian, london=london, new_york=ny)
        blocks.append(block)

    res = H1Engine.evaluate_blocks(blocks, dataset_id="DS_TEST", symbol="EURUSD", timeframe="1m")
    assert res.status == StatisticalResultStatus.VALID
    assert res.matched_days_count == 5
    assert res.excluded_days_count == 0
    assert res.omnibus_significant is True
    assert res.kendalls_w == 1.0
    assert len(res.pairwise_results) == 3
    # Check Holm-Bonferroni pairwise results order
    pw_names = [p.pair_name for p in res.pairwise_results]
    assert pw_names == ["Asian_vs_London", "Asian_vs_NY", "London_vs_NY"]


def test_h2_engine_valid_execution() -> None:
    """H2 Engine evaluates SDER across matched blocks."""
    blocks = []
    for i in range(1, 6):
        d = date(2024, 1, 7 + i)
        # Asian: low efficiency (SDER = |1.1005 - 1.1000| / 0.0020 = 0.25)
        asian = _make_obs(d, SessionType.ASIAN, open_p=1.1000, high_p=1.1010, low_p=1.0990, close_p=1.1005)
        # London: medium efficiency (SDER = |1.1040 - 1.1000| / 0.0050 = 0.80)
        london = _make_obs(d, SessionType.LONDON, open_p=1.1000, high_p=1.1045, low_p=1.0995, close_p=1.1040)
        # NY: high efficiency (SDER = |1.1095 - 1.1000| / 0.0100 = 0.95)
        ny = _make_obs(d, SessionType.NEW_YORK, open_p=1.1000, high_p=1.1098, low_p=1.0998, close_p=1.1095)

        block = TradingDayBlock(trading_date=d, asian=asian, london=london, new_york=ny)
        blocks.append(block)

    res = H2Engine.evaluate_blocks(blocks, dataset_id="DS_TEST", symbol="EURUSD", timeframe="1m")
    assert isinstance(res, H2Result)
    assert res.status == StatisticalResultStatus.VALID
    assert res.matched_days_count == 5
    assert res.omnibus_significant is True
    assert res.kendalls_w == 1.0


def test_preflight_auditor_mock() -> None:
    """Verify R001PreflightAuditor instantiates data contract cleanly."""
    auditor = R001PreflightAuditor()
    assert auditor.contract is not None
