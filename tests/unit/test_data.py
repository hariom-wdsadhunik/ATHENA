"""Unit tests for ATHENA v2 data layer (athena.data)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from athena.core.exceptions import DataCleaningError, DataIngestionError, DateRangeBoundsError, SchemaMismatchError
from athena.data import DataCleaner, DataLoader, OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema


@pytest.fixture
def sample_ohlcv_table() -> pa.Table:
    """Fixture generating a valid PyArrow OHLCV table with 10 bars."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(10)]

    symbols = ["BTC-USDT"] * 10
    opens = [100.0 + i for i in range(10)]
    highs = [105.0 + i for i in range(10)]
    lows = [98.0 + i for i in range(10)]
    closes = [102.0 + i for i in range(10)]
    volumes = [10.0 * (i + 1) for i in range(10)]

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


class TestDataSchemas:
    """Test suite for PyArrow schema validation."""

    def test_schema_validation_success(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify schema validation passes for a compliant table."""
        validate_pyarrow_schema(sample_ohlcv_table, OHLCV_PYARROW_SCHEMA)

    def test_schema_validation_missing_column(self) -> None:
        """Verify SchemaMismatchError raised when required column is missing."""
        invalid_table = pa.Table.from_arrays(
            [pa.array([100.0], type=pa.float64())],
            names=["open"],
        )
        with pytest.raises(SchemaMismatchError) as exc_info:
            validate_pyarrow_schema(invalid_table, OHLCV_PYARROW_SCHEMA)

        assert "Missing columns" in str(exc_info.value)


class TestDataLoader:
    """Test suite for DataLoader ingestion, slicing, and filtering."""

    def test_load_parquet_file(self, tmp_path: Path, sample_ohlcv_table: pa.Table) -> None:
        """Verify Parquet file loading and date slicing."""
        file_path = tmp_path / "btc_1m.parquet"
        pq.write_table(sample_ohlcv_table, file_path)

        loader = DataLoader()
        start = datetime(2025, 1, 1, 0, 2, tzinfo=timezone.utc)
        end = datetime(2025, 1, 1, 0, 5, tzinfo=timezone.utc)

        result_table = loader.load_ohlcv(file_path, "BTC-USDT", start, end)

        assert result_table.num_rows == 4
        assert result_table.schema == OHLCV_PYARROW_SCHEMA

    def test_file_not_found_raises_ingestion_error(self) -> None:
        """Verify DataIngestionError when file is missing."""
        loader = DataLoader()
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        end = datetime(2025, 1, 2, tzinfo=timezone.utc)

        with pytest.raises(DataIngestionError):
            loader.load_ohlcv("nonexistent_data.parquet", "BTC-USDT", start, end)

    def test_empty_date_range_raises_bounds_error(self, tmp_path: Path, sample_ohlcv_table: pa.Table) -> None:
        """Verify DateRangeBoundsError when requested date range has 0 rows."""
        file_path = tmp_path / "btc_1m.parquet"
        pq.write_table(sample_ohlcv_table, file_path)

        loader = DataLoader()
        out_of_bounds_start = datetime(2030, 1, 1, tzinfo=timezone.utc)
        out_of_bounds_end = datetime(2030, 1, 2, tzinfo=timezone.utc)

        with pytest.raises(DateRangeBoundsError):
            loader.load_ohlcv(file_path, "BTC-USDT", out_of_bounds_start, out_of_bounds_end)


class TestDataCleaner:
    """Test suite for DataCleaner verification and imputation."""

    def test_clean_ohlcv_success(self, sample_ohlcv_table: pa.Table) -> None:
        """Verify cleaning a valid table succeeds without error."""
        cleaner = DataCleaner()
        cleaned = cleaner.clean_ohlcv(sample_ohlcv_table)

        assert cleaned.num_rows == 10
        assert cleaned.schema == OHLCV_PYARROW_SCHEMA

    def test_clean_ohlcv_high_low_violation(self) -> None:
        """Verify DataCleaningError raised when high < max(open, close)."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
        invalid_table = pa.Table.from_arrays(
            [
                pa.array([base_time], type=pa.timestamp("ns", tz="UTC")),
                pa.array(["BTC-USDT"], type=pa.string()),
                pa.array([100.0], type=pa.float64()),
                pa.array([90.0], type=pa.float64()),  # High < Open (Invalid)
                pa.array([85.0], type=pa.float64()),
                pa.array([95.0], type=pa.float64()),
                pa.array([10.0], type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        cleaner = DataCleaner()
        with pytest.raises(DataCleaningError) as exc_info:
            cleaner.clean_ohlcv(invalid_table)

        assert "High price violation" in str(exc_info.value)

    def test_clean_ohlcv_non_monotonic_timestamps(self) -> None:
        """Verify DataCleaningError raised when timestamps are non-monotonic."""
        base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
        unordered_times = [base_time + timedelta(minutes=1), base_time]  # Unordered

        invalid_table = pa.Table.from_arrays(
            [
                pa.array(unordered_times, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["BTC-USDT"] * 2, type=pa.string()),
                pa.array([100.0, 101.0], type=pa.float64()),
                pa.array([105.0, 106.0], type=pa.float64()),
                pa.array([98.0, 99.0], type=pa.float64()),
                pa.array([102.0, 103.0], type=pa.float64()),
                pa.array([10.0, 12.0], type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        cleaner = DataCleaner()
        with pytest.raises(DataCleaningError) as exc_info:
            cleaner.clean_ohlcv(invalid_table)

        assert "Non-monotonic" in str(exc_info.value)
