"""Unit tests for ATHENA Milestone M4.5 Data Management Layer (ENG-22)."""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import DataIngestionError
from athena.data.adapters import (
    ADAPTER_REGISTRY,
    BinanceAdapter,
    MT5DataAdapter,
    SourceConfig,
    TradingViewAdapter,
)
from athena.data.health import DatasetHealthCalculator, HealthStatus
from athena.data.registry import DatasetRecord
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.data.service import DataManagementService
from athena.data.validation import (
    DatasetValidationReport,
    DataValidator,
)


@pytest.fixture
def temp_workspace() -> Path:
    """Fixture providing temporary workspace directory."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def sample_mt5_csv(temp_workspace: Path) -> Path:
    """Fixture producing synthetic MT5 format CSV dataset."""
    csv_file = temp_workspace / "EURUSD_M5.csv"
    base_time = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    lines = ["<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>"]

    np.random.seed(42)
    price = 1.0800
    for i in range(100):
        dt = base_time + timedelta(minutes=5 * i)
        d_str = dt.strftime("%Y.%m.%d")
        t_str = dt.strftime("%H:%M")
        change = np.random.normal(0, 0.0005)
        op = price
        cl = price + change
        hi = max(op, cl) + 0.0002
        lo = min(op, cl) - 0.0002
        vol = 150 + i
        lines.append(f"{d_str}\t{t_str}\t{op:.5f}\t{hi:.5f}\t{lo:.5f}\t{cl:.5f}\t{vol}")
        price = cl

    csv_file.write_text("\n".join(lines), encoding="utf-8")
    return csv_file


class TestDataAdapters:
    """Test suite for Open/Closed source data adapters."""

    def test_mt5_adapter_parsing(self, sample_mt5_csv: Path) -> None:
        adapter = MT5DataAdapter()
        config = SourceConfig(source_type="mt5", symbol="EURUSD", timeframe="5m", asset_class="forex")
        table = adapter.parse_csv(sample_mt5_csv, config)

        assert isinstance(table, pa.Table)
        assert table.num_rows == 100
        assert table.column_names == ["timestamp", "symbol", "open", "high", "low", "close", "volume"]

    def test_adapter_registry_get_success_and_failure(self) -> None:
        mt5_ad = ADAPTER_REGISTRY.get("mt5")
        assert isinstance(mt5_ad, MT5DataAdapter)

        tv_ad = ADAPTER_REGISTRY.get("tradingview")
        assert isinstance(tv_ad, TradingViewAdapter)

        bn_ad = ADAPTER_REGISTRY.get("binance")
        assert isinstance(bn_ad, BinanceAdapter)

        with pytest.raises(DataIngestionError):
            ADAPTER_REGISTRY.get("nonexistent_source")


class TestDataValidator:
    """Test suite for 14-rule Multi-Rule Data Validation Engine."""

    def test_validator_clean_dataset(self) -> None:
        validator = DataValidator()
        base_time = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(50)]
        symbols = ["EURUSD"] * 50
        opens = [1.08 + i * 0.0001 for i in range(50)]
        highs = [o + 0.0005 for o in opens]
        lows = [o - 0.0005 for o in opens]
        closes = [o + 0.0002 for o in opens]
        vols = [100.0] * 50

        table = pa.Table.from_arrays(
            [
                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                pa.array(symbols, type=pa.string()),
                pa.array(opens, type=pa.float64()),
                pa.array(highs, type=pa.float64()),
                pa.array(lows, type=pa.float64()),
                pa.array(closes, type=pa.float64()),
                pa.array(vols, type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        report = validator.validate(table, symbol="EURUSD", timeframe="5m")

        assert isinstance(report, DatasetValidationReport)
        assert report.is_valid is True
        assert report.critical_violations_count == 0
        assert report.total_rows == 50

    def test_validator_detects_ohlc_and_duplicate_violations(self) -> None:
        validator = DataValidator()
        base_time = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
        timestamps = [base_time, base_time]  # Duplicate timestamp
        symbols = ["EURUSD", "EURUSD"]
        opens = [1.08, 1.08]
        highs = [1.07, 1.09]  # Invalid High < Open
        lows = [1.06, 1.07]
        closes = [1.08, 1.08]
        vols = [100.0, 100.0]

        table = pa.Table.from_arrays(
            [
                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                pa.array(symbols, type=pa.string()),
                pa.array(opens, type=pa.float64()),
                pa.array(highs, type=pa.float64()),
                pa.array(lows, type=pa.float64()),
                pa.array(closes, type=pa.float64()),
                pa.array(vols, type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )

        report = validator.validate(table, symbol="EURUSD", timeframe="5m")

        assert report.is_valid is False
        assert report.critical_violations_count > 0
        assert report.duplicate_candles_count >= 1


class TestHealthCalculator:
    """Test suite for deterministic Health Score calculation."""

    def test_health_calculator_perfect_and_degraded(self) -> None:
        calc = DatasetHealthCalculator()
        now_utc = datetime.now(tz=UTC).isoformat()

        report_clean = DatasetValidationReport(
            dataset_symbol="EURUSD",
            timeframe="5m",
            total_rows=100,
            validation_timestamp_utc=now_utc,
            is_valid=True,
            critical_violations_count=0,
            warning_violations_count=0,
            info_violations_count=0,
            missing_candles_count=0,
            duplicate_candles_count=0,
            invalid_ohlc_count=0,
        )

        score_clean, status_clean = calc.calculate(report_clean)
        assert score_clean == 100.0
        assert status_clean == HealthStatus.EXCELLENT

        report_degraded = DatasetValidationReport(
            dataset_symbol="EURUSD",
            timeframe="5m",
            total_rows=100,
            validation_timestamp_utc=now_utc,
            is_valid=False,
            critical_violations_count=2,
            warning_violations_count=1,
            info_violations_count=0,
            missing_candles_count=10,
            duplicate_candles_count=2,
            invalid_ohlc_count=1,
        )

        score_deg, status_deg = calc.calculate(report_degraded)
        assert score_deg < 50.0
        assert status_deg == HealthStatus.CRITICAL


class TestDataManagementService:
    """Test suite for DataManagementService master gateway."""

    def test_import_and_verify_lifecycle(self, temp_workspace: Path, sample_mt5_csv: Path) -> None:
        datasets_dir = temp_workspace / "datasets"
        service = DataManagementService(registry_dir=datasets_dir)

        record = service.import_dataset(
            source_path=sample_mt5_csv,
            symbol="EURUSD",
            timeframe="5m",
            asset_class="forex",
            source_type="mt5",
        )

        assert isinstance(record, DatasetRecord)
        assert record.symbol == "EURUSD"
        assert record.timeframe == "5M"
        assert record.asset_class == "forex"
        assert record.health_score == 100.0
        assert record.health_status == "EXCELLENT"

        # Verify integrity on disk
        verified = service.verify_dataset_integrity(record.dataset_id)
        assert verified is True

        # Test listing datasets
        listed = service.list_datasets(symbol="EURUSD")
        assert len(listed) == 1
        assert listed[0].dataset_id == record.dataset_id
