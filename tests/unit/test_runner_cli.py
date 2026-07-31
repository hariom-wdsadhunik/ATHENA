"""Unit tests for ATHENA v2 PipelineRunner and CLI (athena.core.runner & athena.cli)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile

import numpy as np
import pyarrow as pa
import pytest
from typer.testing import CliRunner

from athena.cli import app
from athena.config import (
    DatasetConfig,
    ExperimentConfig,
    FeatureConfig,
    FeeModelConfig,
    SimulationConfig,
    SlippageModelConfig,
    StrategyConfig,
    TransformerConfig,
    ValidationConfig,
)
from athena.core.runner import PipelineRunner
from athena.core.types import TimeFrame
from athena.data.schemas import OHLCV_PYARROW_SCHEMA

runner_cli = CliRunner()


@pytest.fixture
def sample_config_yaml_and_market_table() -> tuple[Path, pa.Table]:
    """Fixture producing temporary experiment config YAML and PyArrow market table."""
    tmp_dir = Path(tempfile.mkdtemp())
    config_path = tmp_dir / "exp_001.yaml"
    data_path = tmp_dir / "btc_usd.parquet"

    # Produce 100 rows of synthetic OHLCV data
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100

    np.random.seed(42)
    closes = 100.0 + np.cumsum(np.random.normal(0.1, 0.5, 100))
    opens = closes - 0.1
    highs = closes + 0.5
    lows = closes - 0.5
    volumes = np.full(100, 50.0)

    table = pa.Table.from_arrays(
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

    import pyarrow.parquet as pq
    pq.write_table(table, data_path)

    dataset_cfg = DatasetConfig(
        symbol="BTC-USDT",
        timeframe=TimeFrame.MINUTE_1,
        start_date=base_time,
        end_date=base_time + timedelta(days=1),
        source_uri=str(data_path),
    )
    feature_cfg = FeatureConfig(
        transformers=[
            TransformerConfig(name="frac_diff", parameters={"d": 0.4}),
            TransformerConfig(name="zscore", parameters={"window": 20}),
        ]
    )
    strategy_cfg = StrategyConfig(
        name="MeanReversionStrategy",
        class_name="MeanReversionStrategy",
        parameters={"zscore_col": "zscore_20", "entry_threshold": 1.5},
    )

    config = ExperimentConfig(
        experiment_id="exp_test_run",
        researcher="Lead Architect",
        dataset=dataset_cfg,
        feature_pipeline=feature_cfg,
        strategy=strategy_cfg,
        simulation=SimulationConfig(initial_capital=100000.0),
        validation=ValidationConfig(target_sharpe=0.0, confidence_level=0.95, trials_count=1),
    )
    config.to_yaml(config_path)

    return config_path, table


class TestPipelineRunnerAndCLI:
    """Test suite for PipelineRunner and CLI commands."""

    def test_pipeline_runner_end_to_end(self, sample_config_yaml_and_market_table: tuple[Path, pa.Table]) -> None:
        """Verify PipelineRunner executes end-to-end experiment lifecycle."""
        config_path, market_table = sample_config_yaml_and_market_table
        pipeline_runner = PipelineRunner()

        with tempfile.TemporaryDirectory() as out_dir:
            result = pipeline_runner.execute_experiment(
                config_path=config_path,
                output_dir=out_dir,
                data_table_override=market_table,
            )

            assert result["experiment_id"] == "exp_test_run"
            assert len(result["sha256"]) == 64

            exp_dir = Path(out_dir) / "exp_test_run"
            assert (exp_dir / "config.yaml").exists()
            assert (exp_dir / "metrics.json").exists()
            assert (exp_dir / "checksum.sha256").exists()
            assert (exp_dir / "report.md").exists()
            assert (exp_dir / "tearsheet.html").exists()
            assert (exp_dir / "cleaned_data.parquet").exists()

    def test_cli_version_command(self) -> None:
        """Verify CLI version command output."""
        result = runner_cli.invoke(app, ["version"])
        assert result.exit_code == 0
        assert "ATHENA v2" in result.stdout

    def test_cli_validate_config_command(self, sample_config_yaml_and_market_table: tuple[Path, pa.Table]) -> None:
        """Verify CLI validate-config command."""
        config_path, _ = sample_config_yaml_and_market_table
        result = runner_cli.invoke(app, ["validate-config", "--config", str(config_path)])
        assert result.exit_code == 0
        assert "OK: Configuration" in result.stdout

    def test_cli_run_command(self, sample_config_yaml_and_market_table: tuple[Path, pa.Table]) -> None:
        """Verify CLI run command execution."""
        config_path, _ = sample_config_yaml_and_market_table
        with tempfile.TemporaryDirectory() as tmp_out:
            result = runner_cli.invoke(app, ["run", "--config", str(config_path), "--output-dir", tmp_out])
            assert result.exit_code == 0
            assert "SUCCESS: Experiment 'exp_test_run' completed successfully!" in result.stdout
