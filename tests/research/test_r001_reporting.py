"""Unit tests for ATHENA R001 Report Generator.

Verifies:
  1. R001ReportGenerator emission of 4-layer Markdown structure.
  2. Mandatory Scientific Claim Firewall disclaimer block inclusion.
  3. Bitwise deterministic Markdown report generation via override_timestamp.
"""

from datetime import UTC, date, datetime, timedelta

from athena.research.r001.models import (
    DatasetReference,
    SessionObservation,
    SessionType,
    TradingDayBlock,
)
from athena.research.r001.reporting import R001ReportGenerator
from athena.research.r001.runner import R001DatasetRunner, R001StudyAggregator


def _make_block(t_date: date, base_price: float = 100.0) -> TradingDayBlock:
    """Helper creating a complete TradingDayBlock with 3 sessions."""
    def _sess(s_type: SessionType, start_h: int, p_offset: float) -> SessionObservation:
        st = datetime(t_date.year, t_date.month, t_date.day, start_h, 0, tzinfo=UTC)
        return SessionObservation(
            trading_date=t_date,
            session_type=s_type,
            dataset_id="DS_TEST_001",
            symbol="EURUSD",
            timeframe="5m",
            bars_count=96,
            start_time=st,
            end_time=st + timedelta(hours=8),
            open_price=base_price + p_offset,
            high_price=base_price + p_offset + 5.0,
            low_price=base_price + p_offset - 5.0,
            close_price=base_price + p_offset + 2.0,
        )

    return TradingDayBlock(
        trading_date=t_date,
        asian=_sess(SessionType.ASIAN, 0, 0.0),
        london=_sess(SessionType.LONDON, 8, 1.0),
        new_york=_sess(SessionType.NEW_YORK, 16, 2.0),
    )


def test_generate_markdown_report_structure() -> None:
    """Verify R001ReportGenerator creates correct 4-layer Markdown report with mandatory firewall disclaimer."""
    dataset_ref = DatasetReference(
        dataset_id="DS_TEST_001",
        symbol="EURUSD",
        timeframe="5m",
        sha256="a" * 64,
        rows=1000,
        start_timestamp="2024-01-01T00:00:00Z",
        end_timestamp="2024-01-31T23:59:59Z",
    )
    start_d = date(2024, 1, 2)
    blocks = [_make_block(start_d + timedelta(days=i)) for i in range(5)]

    runner = R001DatasetRunner(
        dataset_ref=dataset_ref,
        blocks=blocks,
        bootstrap_iterations=5,
        random_seed=42,
    )
    ds_res = runner.execute()

    aggregator = R001StudyAggregator(alpha=0.01)
    study_res = aggregator.aggregate([ds_res])

    report = R001ReportGenerator.generate_markdown_report(study_res, override_timestamp="2024-09-09T14:00:00Z")

    assert "# ATHENA RESEARCH PROGRAM R001 — FINAL STATISTICAL REPORT" in report
    assert "## LAYER 1: EMPIRICAL OBSERVATIONS SUMMARY" in report
    assert "## LAYER 2: PRIMARY HYPOTHESIS STATISTICAL TEST RESULTS" in report
    assert "## LAYER 3: CONTROLLED METHODOLOGICAL VALIDATION RESULTS" in report
    assert "## LAYER 4: GLOBAL CONFIRMATORY FWER & SCIENTIFIC SYNTHESIS" in report
    assert "## SCIENTIFIC CLAIM FIREWALL DISCLAIMER" in report
    assert "> [!IMPORTANT]" in report
    assert "NOT TRADING ADVICE / NO STRATEGY INFERENCE" in report
    assert "NO PARAMETER OPTIMIZATION" in report
    assert "NO REAL-CORPUS INFERENTIAL CONFIRMATION" in report


def test_markdown_report_determinism() -> None:
    """Verify override_timestamp produces bitwise identical Markdown reports."""
    dataset_ref = DatasetReference(
        dataset_id="DS_TEST_001",
        symbol="EURUSD",
        timeframe="5m",
        sha256="a" * 64,
        rows=1000,
        start_timestamp="2024-01-01T00:00:00Z",
        end_timestamp="2024-01-31T23:59:59Z",
    )
    start_d = date(2024, 1, 2)
    blocks = [_make_block(start_d + timedelta(days=i)) for i in range(5)]

    runner = R001DatasetRunner(
        dataset_ref=dataset_ref,
        blocks=blocks,
        bootstrap_iterations=5,
        random_seed=42,
    )
    ds_res = runner.execute()

    aggregator = R001StudyAggregator(alpha=0.01)
    study_res = aggregator.aggregate([ds_res])

    fixed_ts = "2024-09-09T14:00:00Z"
    report1 = R001ReportGenerator.generate_markdown_report(study_res, override_timestamp=fixed_ts)
    report2 = R001ReportGenerator.generate_markdown_report(study_res, override_timestamp=fixed_ts)

    assert report1 == report2
