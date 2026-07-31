from datetime import datetime, timezone, timedelta
from pathlib import Path
import pyarrow as pa
import pytest
from typer.testing import CliRunner

from athena.cli import app
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.runner import PipelineRunner


def create_sample_ohlcv_table(num_bars: int = 60) -> pa.Table:
    base_time = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(num_bars)]
    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["BTCUSDT"] * num_bars, type=pa.string()),
            pa.array([100.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
            pa.array([105.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
            pa.array([95.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
            pa.array([102.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
            pa.array([10.0] * num_bars, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


def test_pipeline_runner_execution(tmp_path: Path) -> None:
    config_content = f"""
experiment_id: "exp_runner_test"
researcher: "Lead Architect"
dataset:
  symbol: "BTCUSDT"
  timeframe: "1m"
  start_date: "2024-01-01T00:00:00Z"
  end_date: "2024-01-01T01:00:00Z"
  source_uri: "dummy.parquet"
feature_pipeline:
  transformers:
    - name: "FractionalDiffTransformer"
      parameters:
        d: 0.4
strategy:
  class_name: "MeanReversionStrategy"
  parameters:
    zscore_col: "zscore_20"
simulation:
  initial_capital: 100000.0
validation:
  benchmark_sharpe: 0.0
  confidence_level: 0.95
"""
    config_file = tmp_path / "experiment.yaml"
    config_file.write_text(config_content, encoding="utf-8")

    data_table = create_sample_ohlcv_table(60)

    runner = PipelineRunner()
    result = runner.execute_experiment(
        config_path=config_file,
        output_dir=tmp_path / "artifacts",
        data_table_override=data_table,
    )

    assert result["experiment_id"] == "exp_runner_test"
    assert len(result["sha256"]) == 64
    assert Path(result["artifact_dir"]).exists()


def test_cli_version() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "ATHENA v2" in result.stdout
