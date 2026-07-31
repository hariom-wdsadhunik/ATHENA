"""Unit tests for ATHENA v2 Storage and Reporting layers (athena.storage & athena.reporting)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import StorageError
from athena.models.research import Metric, ValidationResult
from athena.reporting import ReportGenerator
from athena.simulation.result import SimulationResult
from athena.storage import StorageRepository


@pytest.fixture
def sample_simulation_and_validation() -> tuple[SimulationResult, ValidationResult]:
    """Fixture producing mock simulation and validation result objects."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(50)]
    symbols = ["ETH-USDT"] * 50

    equity = 100000.0 * np.exp(np.linspace(0, 0.05, 50))
    equity_table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(equity, type=pa.float64()),
            pa.array(equity - 100000.0, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "equity", "pnl"],
    )

    trade_table = pa.Table.from_batches([], schema=pa.schema([("trade_id", pa.string())]))
    position_table = pa.Table.from_batches([], schema=pa.schema([("position_units", pa.float64())]))

    sim_res = SimulationResult(
        equity_table=equity_table,
        trade_table=trade_table,
        position_table=position_table,
        initial_capital=100000.0,
    )

    val_res = ValidationResult(
        experiment_id="exp_test_001",
        probabilistic_sharpe_ratio=0.98,
        deflated_sharpe_ratio=0.96,
        p_value=0.04,
        is_statistically_significant=True,
        metrics=[Metric(name="sharpe_ratio", value=2.1, unit="ratio")],
    )

    return sim_res, val_res


class TestStorageAndReporting:
    """Test suite for StorageRepository and ReportGenerator."""

    def test_storage_save_and_load_artifact(self) -> None:
        """Verify StorageRepository saves artifact and verifies SHA-256 integrity."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = StorageRepository()
            config_dict = {"experiment_name": "test_exp", "strategy": "mean_reversion"}
            metrics_dict = {"total_return": 0.15, "sharpe_ratio": 2.1}

            sha256_hash = repo.save_artifact("exp_001", config_dict, metrics_dict, base_dir=tmp_dir)
            assert isinstance(sha256_hash, str)
            assert len(sha256_hash) == 64  # SHA-256 hex length

            loaded = repo.load_artifact("exp_001", base_dir=tmp_dir)
            assert loaded["config"] == config_dict
            assert loaded["metrics"] == metrics_dict
            assert loaded["sha256"] == sha256_hash

    def test_storage_corrupted_checksum_raises_storage_error(self) -> None:
        """Verify StorageRepository detects corrupted checksum and raises StorageError."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = StorageRepository()
            config_dict = {"name": "exp_corrupt"}
            metrics_dict = {"sharpe": 1.5}

            repo.save_artifact("exp_corrupt", config_dict, metrics_dict, base_dir=tmp_dir)

            # Corrupt the checksum file
            checksum_path = Path(tmp_dir) / "exp_corrupt" / "checksum.sha256"
            checksum_path.write_text("0" * 64, encoding="utf-8")

            with pytest.raises(StorageError) as exc_info:
                repo.load_artifact("exp_corrupt", base_dir=tmp_dir)

            assert "SHA-256 integrity check failed" in str(exc_info.value)

    def test_storage_save_and_load_parquet_table(self) -> None:
        """Verify PyArrow table Parquet persistence."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = StorageRepository()
            table = pa.Table.from_arrays([pa.array([1, 2, 3]), pa.array(["a", "b", "c"])], names=["col1", "col2"])

            file_path = Path(tmp_dir) / "test.parquet"
            saved_path = repo.save_table(table, file_path)
            assert saved_path.exists()

            loaded_table = repo.load_table(file_path)
            assert loaded_table.num_rows == 3
            assert loaded_table.column_names == ["col1", "col2"]

    def test_report_generator_markdown_json_and_tearsheet(
        self,
        sample_simulation_and_validation: tuple[SimulationResult, ValidationResult],
    ) -> None:
        """Verify ReportGenerator generates Markdown, JSON, and HTML reports."""
        sim_res, val_res = sample_simulation_and_validation
        generator = ReportGenerator()

        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = Path(tmp_dir) / "report.md"
            json_path = Path(tmp_dir) / "report.json"
            html_path = Path(tmp_dir) / "tearsheet.html"

            res_md = generator.generate_markdown_report(val_res, sim_res, md_path)
            res_json = generator.generate_json_report(val_res, sim_res, json_path)
            res_html = generator.generate_tearsheet(val_res, sim_res, html_path)

            assert res_md.exists() and res_md.stat().st_size > 0
            assert res_json.exists() and res_json.stat().st_size > 0
            assert res_html.exists() and res_html.stat().st_size > 0
            assert "ATHENA v2" in res_md.read_text(encoding="utf-8")
            assert "ATHENA v2" in res_html.read_text(encoding="utf-8")
