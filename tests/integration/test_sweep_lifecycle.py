"""Integration test suite for ATHENA Multi-Experiment Sweep Lifecycle (ENG-11)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from athena.catalog.registry import ExperimentRegistry
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.orchestration.engine import MultiExperimentOrchestrator
from athena.orchestration.models import SweepConfig, SweepResult, SweepStatus


def create_ohlcv_dataset(file_path: Path, num_bars: int = 120) -> None:
    """Write real OHLCV dataset to disk for integration backtesting."""
    base_time = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(num_bars)]
    closes = [100.0 + 8.0 * np.sin(i / 6.0) + (i % 4) * 0.4 for i in range(num_bars)]
    highs = [c + 1.5 for c in closes]
    lows = [c - 1.5 for c in closes]
    opens = [c - 0.2 for c in closes]

    table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["BTCUSDT"] * num_bars, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array([10.0] * num_bars, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )
    pq.write_table(table, file_path)


class TestSweepIntegrationLifecycle:
    """Integration test suite executing multi-experiment sweeps end-to-end."""

    def test_grid_sweep_lifecycle_end_to_end(self, tmp_path: Path) -> None:
        """Execute complete grid sweep lifecycle and verify manifests and catalog."""
        data_file = tmp_path / "btc_m1.parquet"
        create_ohlcv_dataset(data_file, num_bars=120)

        base_config_path = tmp_path / "base_exp.yaml"
        base_dict: dict[str, Any] = {
            "experiment_id": "exp_base_grid",
            "researcher": "Integration Test",
            "dataset": {
                "symbol": "BTCUSDT",
                "timeframe": "1m",
                "start_date": "2024-01-01T00:00:00Z",
                "end_date": "2024-01-01T02:00:00Z",
                "file_path": str(data_file),
                "source_uri": str(data_file),
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "FractionalDiffTransformer", "parameters": {"d": 0.4}},
                    {"name": "RollingZScoreTransformer", "parameters": {"window": 20}},
                ]
            },
            "strategy": {
                "class_name": "MeanReversionStrategy",
                "parameters": {"zscore_col": "zscore_20", "entry_threshold": 1.5},
            },
            "simulation": {"initial_capital": 100000.0},
            "validation": {"benchmark_sharpe": 0.0, "confidence_level": 0.95, "trials_count": 1},
        }
        with open(base_config_path, "w", encoding="utf-8") as f:
            json.dump(base_dict, f)

        sweep_yaml = tmp_path / "sweep_grid.yaml"
        sweep_data: dict[str, Any] = {
            "sweep_id": "SWP_INT_GRID_001",
            "base_config": str(base_config_path),
            "search_type": "grid",
            "search_space": {
                "strategy.parameters.entry_threshold": [1.0, 1.5, 2.0],
            },
            "metric_name": "sharpe_ratio",
            "mode": "max",
        }
        with open(sweep_yaml, "w", encoding="utf-8") as f:
            json.dump(sweep_data, f)

        cfg = SweepConfig.from_yaml(sweep_yaml)
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        result = orchestrator.run_sweep(cfg)

        assert isinstance(result, SweepResult)
        assert result.status == SweepStatus.COMPLETED
        assert result.n_planned == 3
        assert result.n_attempted == 3
        assert result.n_successful == 3
        assert result.n_failed == 0
        assert result.trials_count == 3
        assert result.best_trial_id is not None
        assert result.best_nominal_sharpe is not None
        assert result.best_dsr is not None
        assert 0.0 <= result.best_dsr <= 1.0

        # Verify Manifest
        manifest_file = tmp_path / "sweeps" / "SWP_INT_GRID_001" / "sweep_manifest.json"
        assert manifest_file.is_file()
        with open(manifest_file, encoding="utf-8") as f:
            manifest = json.load(f)
        assert manifest["sweep_id"] == "SWP_INT_GRID_001"
        assert manifest["status"] == "COMPLETED"
        assert manifest["trials_count"] == 3

        # Verify Checkpoint
        ckpt_file = tmp_path / "sweeps" / "SWP_INT_GRID_001" / "checkpoint.json"
        assert ckpt_file.is_file()

        # Verify Trials Ledger
        ledger_file = tmp_path / "sweeps" / "SWP_INT_GRID_001" / "trials.jsonl"
        assert ledger_file.is_file()
        with open(ledger_file, encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
        assert len(lines) == 3

        # Verify Catalog
        registry_file = tmp_path / "artifacts" / "catalog" / "registry.json"
        assert registry_file.is_file()
        registry = ExperimentRegistry(registry_file=registry_file)
        assert registry.count() == 3

    def test_random_sweep_lifecycle_end_to_end(self, tmp_path: Path) -> None:
        """Execute random sweep lifecycle with seeded sampling."""
        data_file = tmp_path / "btc_m1_random.parquet"
        create_ohlcv_dataset(data_file, num_bars=120)

        base_dict: dict[str, Any] = {
            "experiment_id": "exp_base_random",
            "researcher": "Integration Test",
            "dataset": {
                "symbol": "BTCUSDT",
                "timeframe": "1m",
                "start_date": "2024-01-01T00:00:00Z",
                "end_date": "2024-01-01T02:00:00Z",
                "file_path": str(data_file),
                "source_uri": str(data_file),
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "FractionalDiffTransformer", "parameters": {"d": 0.4}},
                    {"name": "RollingZScoreTransformer", "parameters": {"window": 20}},
                ]
            },
            "strategy": {
                "class_name": "MeanReversionStrategy",
                "parameters": {"zscore_col": "zscore_20", "entry_threshold": 1.5},
            },
            "simulation": {"initial_capital": 100000.0},
            "validation": {"benchmark_sharpe": 0.0, "confidence_level": 0.95, "trials_count": 1},
        }

        cfg = SweepConfig(
            sweep_id="SWP_INT_RAND_001",
            base_config=base_dict,
            search_type="random",
            search_space={
                "strategy.parameters.entry_threshold": {"type": "float", "low": 1.0, "high": 2.5, "num": 10},
            },
            n_trials=4,
            random_seed=4242,
        )

        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        result = orchestrator.run_sweep(cfg)

        assert result.status == SweepStatus.COMPLETED
        assert result.n_planned == 4
        assert result.n_attempted == 4
        assert result.n_successful == 4
        assert result.best_trial_id is not None
        assert result.best_dsr is not None
