"""Unit tests for ATHENA R001 Program Runner and Aggregator.

Verifies:
  1. R001DatasetRunner single-dataset H1..H5 execution, BCa bootstrap integration, and local Family A FWER adjustment.
  2. R001StudyAggregator multi-dataset 70-unit Family A Holm-Bonferroni FWER step-down adjustment.
  3. R001StudyResult.to_deterministic_dict() bitwise reproducible serialization.
"""

from datetime import UTC, date, datetime, timedelta

import pytest

from athena.research.r001.models import (
    DatasetReference,
    R001DatasetResult,
    R001StudyResult,
    SessionObservation,
    SessionType,
    TradingDayBlock,
)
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


@pytest.fixture
def sample_dataset_ref() -> DatasetReference:
    """Fixture returning a sample DatasetReference."""
    return DatasetReference(
        dataset_id="DS_TEST_001",
        symbol="EURUSD",
        timeframe="5m",
        sha256="a" * 64,
        rows=1000,
        start_timestamp="2024-01-01T00:00:00Z",
        end_timestamp="2024-01-31T23:59:59Z",
    )


@pytest.fixture
def sample_blocks() -> list[TradingDayBlock]:
    """Fixture returning 10 synthetic trading day blocks."""
    start_d = date(2024, 1, 2)
    return [_make_block(start_d + timedelta(days=i), base_price=100.0 + i) for i in range(10)]


def test_dataset_runner_execution(sample_dataset_ref: DatasetReference, sample_blocks: list[TradingDayBlock]) -> None:
    """Test R001DatasetRunner execution on a single dataset across H1..H5."""
    runner = R001DatasetRunner(
        dataset_ref=sample_dataset_ref,
        blocks=sample_blocks,
        bootstrap_iterations=10,
        random_seed=42,
        alpha=0.01,
    )
    result = runner.execute()

    assert isinstance(result, R001DatasetResult)
    assert result.dataset_ref.dataset_id == "DS_TEST_001"
    assert result.sample_size_trading_days == 10
    assert result.h1.hypothesis_name == "H1"
    assert result.h2.hypothesis_name == "H2"
    assert result.h3.hypothesis_name == "H3"
    assert result.h4.hypothesis_name == "H4"
    assert result.h5.hypothesis_name == "H5"

    assert len(result.local_family_a.hypotheses) == 5
    assert result.local_family_a.alpha == 0.01
    for h in result.local_family_a.hypotheses:
        assert h.p_value_adjusted_local is not None
        assert h.is_significant_local is not None


def test_study_aggregator_multi_dataset(sample_dataset_ref: DatasetReference, sample_blocks: list[TradingDayBlock]) -> None:
    """Test R001StudyAggregator global Holm-Bonferroni FWER adjustment across multiple datasets."""
    runner1 = R001DatasetRunner(
        dataset_ref=sample_dataset_ref,
        blocks=sample_blocks,
        bootstrap_iterations=5,
        random_seed=42,
    )
    ds_res1 = runner1.execute()

    ref2 = DatasetReference(
        dataset_id="DS_TEST_002",
        symbol="GBPUSD",
        timeframe="5m",
        sha256="b" * 64,
        rows=1000,
        start_timestamp="2024-01-01T00:00:00Z",
        end_timestamp="2024-01-31T23:59:59Z",
    )
    runner2 = R001DatasetRunner(
        dataset_ref=ref2,
        blocks=sample_blocks,
        bootstrap_iterations=5,
        random_seed=43,
    )
    ds_res2 = runner2.execute()

    aggregator = R001StudyAggregator(alpha=0.01)
    study_result = aggregator.aggregate([ds_res1, ds_res2], execution_timestamp_utc="2024-09-09T14:00:00Z")

    assert isinstance(study_result, R001StudyResult)
    assert study_result.total_datasets == 2
    assert study_result.global_family_a.total_tests == 10  # 2 datasets x 5 hypotheses
    assert len(study_result.global_family_a.hypotheses) == 10

    for h in study_result.global_family_a.hypotheses:
        assert h.p_value_adjusted_global is not None
        assert h.is_significant_global is not None


def test_study_result_determinism(sample_dataset_ref: DatasetReference, sample_blocks: list[TradingDayBlock]) -> None:
    """Test R001StudyResult to_deterministic_dict method strips execution timestamp."""
    runner = R001DatasetRunner(
        dataset_ref=sample_dataset_ref,
        blocks=sample_blocks,
        bootstrap_iterations=5,
        random_seed=42,
    )
    ds_res = runner.execute()

    aggregator = R001StudyAggregator(alpha=0.01)
    study_res = aggregator.aggregate([ds_res])

    dict1 = study_res.to_deterministic_dict()
    dict2 = study_res.to_deterministic_dict()

    assert "execution_timestamp_utc" not in dict1
    assert dict1 == dict2
