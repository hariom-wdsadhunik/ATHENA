"""Unit tests for ATHENA R001 dataset input contract engine.

Tests fail-closed validation of dataset identity, SHA-256 fingerprints, UTC timezone,
monotonic chronological ordering, duplicate timestamps, and schema fields.
"""

from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pytest

from athena.research.r001.data_contract import R001DataContract
from athena.research.r001.models import R001DataValidationError


def create_mock_table(
    num_rows: int = 100,
    tz: str = "UTC",
    start_dt: datetime | None = None,
    unordered: bool = False,
    duplicate: bool = False,
    missing_col: str | None = None,
) -> pa.Table:
    """Helper creating synthetic PyArrow OHLCV tables for contract testing."""
    if start_dt is None:
        start_dt = datetime(2024, 1, 1, 0, 0, tzinfo=UTC if tz == "UTC" else None)

    timestamps = [start_dt + timedelta(minutes=i) for i in range(num_rows)]

    if unordered and num_rows >= 2:
        timestamps[0], timestamps[1] = timestamps[1], timestamps[0]

    if duplicate and num_rows >= 2:
        timestamps[1] = timestamps[0]

    # Convert timestamps to PyArrow array with specified timezone
    ts_array = pa.array(timestamps, type=pa.timestamp("ns", tz=tz if tz != "NAIVE" else None))
    opens = pa.array([1.1000 + i * 0.0001 for i in range(num_rows)], type=pa.float64())
    highs = pa.array([1.1050 + i * 0.0001 for i in range(num_rows)], type=pa.float64())
    lows = pa.array([1.0950 + i * 0.0001 for i in range(num_rows)], type=pa.float64())
    closes = pa.array([1.1020 + i * 0.0001 for i in range(num_rows)], type=pa.float64())
    vols = pa.array([100.0] * num_rows, type=pa.float64())

    data = {
        "timestamp": ts_array,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": vols,
    }

    if missing_col and missing_col in data:
        del data[missing_col]

    return pa.Table.from_pydict(data)


def test_validate_table_success() -> None:
    """Verify clean UTC PyArrow Table passes contract validation."""
    contract = R001DataContract()
    table = create_mock_table(num_rows=50, tz="UTC")
    # Should not raise exception
    contract.validate_table(table, dataset_id="DS_TEST")


def test_validate_table_missing_column() -> None:
    """Verify table missing required OHLCV column fails closed."""
    contract = R001DataContract()
    table = create_mock_table(num_rows=10, missing_col="volume")
    with pytest.raises(R001DataValidationError, match="missing required OHLCV columns"):
        contract.validate_table(table, dataset_id="DS_TEST")


def test_validate_table_non_utc() -> None:
    """Verify table with naive or non-UTC timezone fails closed."""
    contract = R001DataContract()
    table_naive = create_mock_table(num_rows=10, tz="NAIVE")
    with pytest.raises(R001DataValidationError, match="must be UTC"):
        contract.validate_table(table_naive, dataset_id="DS_TEST")

    table_est = create_mock_table(num_rows=10, tz="US/Eastern")
    with pytest.raises(R001DataValidationError, match="must be UTC"):
        contract.validate_table(table_est, dataset_id="DS_TEST")


def test_validate_table_unordered_timestamps() -> None:
    """Verify non-monotonic timestamp ordering fails closed."""
    contract = R001DataContract()
    table = create_mock_table(num_rows=10, unordered=True)
    with pytest.raises(R001DataValidationError, match="Chronological validation failed"):
        contract.validate_table(table, dataset_id="DS_TEST")


def test_validate_table_duplicate_timestamps() -> None:
    """Verify duplicate timestamps fail closed."""
    contract = R001DataContract()
    table = create_mock_table(num_rows=10, duplicate=True)
    with pytest.raises(R001DataValidationError, match="Chronological validation failed"):
        contract.validate_table(table, dataset_id="DS_TEST")


def test_verify_dataset_unknown_id() -> None:
    """Verify non-existent dataset ID fails closed."""
    contract = R001DataContract()
    with pytest.raises(R001DataValidationError, match="not found in dataset registry"):
        contract.verify_dataset("DS_NONEXISTENT_999")
