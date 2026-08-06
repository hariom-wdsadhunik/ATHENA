"""Comprehensive Unit Tests for ATHENA v3 Dataset Management Platform (src/athena/datasets/)."""

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pytest
from pydantic import ValidationError

from athena.datasets.fingerprint import FingerprintEngine
from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.datasets.registry import DatasetRegistryV3
from athena.datasets.service import DatasetService
from athena.datasets.storage import StorageEngine
from athena.datasets.validator import DatasetValidator


@pytest.fixture
def temp_datasets_dir(tmp_path: Path) -> Path:
    """Fixture providing a temporary directory for datasets storage."""
    d = tmp_path / "test_datasets"
    d.mkdir(parents=True, exist_ok=True)
    return d


@pytest.fixture
def sample_csv_file(tmp_path: Path) -> Path:
    """Fixture creating a valid sample MT5 CSV export file."""
    csv_file = tmp_path / "EURUSD_M5.csv"
    lines = [
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n",
        "2026.01.01\t10:00:00\t1.0850\t1.0860\t1.0845\t1.0855\t150\t150000\t10\n",
        "2026.01.01\t10:05:00\t1.0855\t1.0870\t1.0850\t1.0865\t200\t200000\t10\n",
        "2026.01.01\t10:10:00\t1.0865\t1.0880\t1.0860\t1.0875\t180\t180000\t10\n",
    ]
    csv_file.write_text("".join(lines), encoding="utf-8")
    return csv_file


class TestDatasetModels:
    """Unit tests for DatasetMetadata and DatasetValidationResult models."""

    def test_validation_result_immutability(self) -> None:
        val = DatasetValidationResult(
            duplicate_rows=0,
            missing_rows=0,
            invalid_ohlc=0,
            unordered_rows=0,
            missing_values=0,
            health_score=100.0,
        )
        assert val.health_score == 100.0
        with pytest.raises(ValidationError):
            val.health_score = 90.0  # type: ignore[misc]

    def test_metadata_pattern_validation(self) -> None:
        meta = DatasetMetadata(
            dataset_id="DS_000001",
            dataset_name="EURUSD_5M_DS_000001",
            asset_class="forex",
            symbol="EURUSD",
            timeframe="5m",
            source_file="raw/DS_000001.csv",
            parquet_file="parquet/DS_000001.parquet",
            sha256="a" * 64,
            rows=100,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
            start_timestamp="2026-01-01T10:00:00",
            end_timestamp="2026-01-01T10:10:00",
            imported_at="2026-01-01T11:00:00",
            validation_score=100.0,
        )
        assert meta.dataset_id == "DS_000001"

        with pytest.raises(ValidationError):
            DatasetMetadata(
                dataset_id="INVALID_ID",
                dataset_name="Test",
                asset_class="forex",
                symbol="EURUSD",
                timeframe="5m",
                source_file="raw/test.csv",
                parquet_file="parquet/test.parquet",
                sha256="a" * 64,
                rows=10,
                columns=[],
                start_timestamp="2026",
                end_timestamp="2026",
                imported_at="2026",
                validation_score=100.0,
            )


class TestDatasetValidator:
    """Unit tests for DatasetValidator."""

    def test_validate_clean_data(self) -> None:
        validator = DatasetValidator()
        timestamps = pa.array([datetime(2026, 1, 1, 10, 0, tzinfo=UTC), datetime(2026, 1, 1, 10, 5, tzinfo=UTC)], type=pa.timestamp("ns", tz="UTC"))
        opens = pa.array([1.0, 1.1], type=pa.float64())
        highs = pa.array([1.2, 1.3], type=pa.float64())
        lows = pa.array([0.9, 1.0], type=pa.float64())
        closes = pa.array([1.1, 1.2], type=pa.float64())
        volumes = pa.array([100.0, 200.0], type=pa.float64())

        tbl = pa.Table.from_arrays(
            [timestamps, opens, highs, lows, closes, volumes],
            names=["timestamp", "open", "high", "low", "close", "volume"],
        )

        res = validator.validate(tbl, timeframe="5m")
        assert res.duplicate_rows == 0
        assert res.unordered_rows == 0
        assert res.invalid_ohlc == 0
        assert res.health_score == 100.0

    def test_validate_ohlc_violations(self) -> None:
        validator = DatasetValidator()
        timestamps = pa.array([datetime(2026, 1, 1, 10, 0, tzinfo=UTC)], type=pa.timestamp("ns", tz="UTC"))
        opens = pa.array([10.0], type=pa.float64())
        highs = pa.array([5.0], type=pa.float64())  # Invalid: high < open
        lows = pa.array([2.0], type=pa.float64())
        closes = pa.array([8.0], type=pa.float64())

        tbl = pa.Table.from_arrays(
            [timestamps, opens, highs, lows, closes],
            names=["timestamp", "open", "high", "low", "close"],
        )

        res = validator.validate(tbl)
        assert res.invalid_ohlc == 1
        assert res.health_score < 100.0


class TestFingerprintEngine:
    """Unit tests for FingerprintEngine."""

    def test_sha256_computation(self, sample_csv_file: Path) -> None:
        sha = FingerprintEngine.compute_sha256(sample_csv_file)
        assert len(sha) == 64

    def test_dataset_id_generation(self, tmp_path: Path) -> None:
        counter_file = tmp_path / "counter.json"
        id1 = FingerprintEngine.generate_dataset_id(counter_file)
        id2 = FingerprintEngine.generate_dataset_id(counter_file)
        assert id1 == "DS_000001"
        assert id2 == "DS_000002"


class TestStorageEngine:
    """Unit tests for StorageEngine."""

    def test_directory_initialization(self, temp_datasets_dir: Path) -> None:
        StorageEngine(base_dir=temp_datasets_dir)
        assert (temp_datasets_dir / "raw").is_dir()
        assert (temp_datasets_dir / "parquet").is_dir()
        assert (temp_datasets_dir / "metadata").is_dir()
        assert (temp_datasets_dir / "validation").is_dir()
        assert (temp_datasets_dir / "registry").is_dir()


class TestDatasetRegistryV3:
    """Unit tests for DatasetRegistryV3."""

    def test_registry_crud_operations(self, temp_datasets_dir: Path) -> None:
        reg = DatasetRegistryV3(registry_dir=temp_datasets_dir / "registry")
        meta = DatasetMetadata(
            dataset_id="DS_000001",
            dataset_name="EURUSD_5M_DS_000001",
            asset_class="forex",
            symbol="EURUSD",
            timeframe="5m",
            source_file="raw/DS_000001.csv",
            parquet_file="parquet/DS_000001.parquet",
            sha256="b" * 64,
            rows=50,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
            start_timestamp="2026-01-01T10:00:00",
            end_timestamp="2026-01-01T10:10:00",
            imported_at="2026-01-01T11:00:00",
            validation_score=95.0,
        )
        val = DatasetValidationResult(
            duplicate_rows=0,
            missing_rows=0,
            invalid_ohlc=0,
            unordered_rows=0,
            missing_values=0,
            health_score=95.0,
        )

        reg.register_dataset(meta, val)
        assert reg.get_dataset("DS_000001") is not None

        listed = reg.list_datasets(symbol="EURUSD")
        assert len(listed) == 1

        deleted = reg.delete_dataset("DS_000001")
        assert deleted is True
        assert reg.get_dataset("DS_000001") is None


class TestDatasetService:
    """Integration test for DatasetService facade."""

    def test_import_dataset_end_to_end(self, temp_datasets_dir: Path, sample_csv_file: Path) -> None:
        service = DatasetService(base_dir=temp_datasets_dir)
        meta = service.import_dataset(
            source_path=sample_csv_file,
            symbol="EURUSD",
            timeframe="5m",
            asset_class="forex",
            broker="MetaTrader 5",
            notes="Unit test dataset",
        )

        assert meta.dataset_id.startswith("DS_")
        assert meta.symbol == "EURUSD"
        assert meta.rows == 3
        assert (temp_datasets_dir / meta.source_file).is_file()
        assert (temp_datasets_dir / meta.parquet_file).is_file()

        # Check retrieval from service
        retrieved = service.get_dataset(meta.dataset_id)
        assert retrieved is not None
        assert retrieved.dataset_id == meta.dataset_id

        # Clean up
        service.delete_dataset(meta.dataset_id)
        assert service.get_dataset(meta.dataset_id) is None
