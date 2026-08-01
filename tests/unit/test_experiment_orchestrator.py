"""Unit tests for ExperimentOrchestrator (ENG-11).

Verifies deterministic execution, artifact reproducibility, configuration immutability,
metadata completeness, and failure propagation.
"""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from athena.config import (
    DatasetConfig,
    ExperimentConfig,
    FeatureConfig,
    SimulationConfig,
    StrategyConfig,
    TransformerConfig,
    ValidationConfig,
)
from athena.core.exceptions import AthenaEngineError
from athena.core.types import TimeFrame
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.models.research import ExperimentResult
from athena.orchestrator import ExperimentOrchestrator


def create_sample_market_table(num_rows: int = 100) -> pa.Table:
    """Helper to generate a clean, valid PyArrow market table for testing."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(num_rows)]
    symbols = ["BTC-USDT"] * num_rows

    np.random.seed(42)
    closes = 100.0 + np.cumsum(np.random.normal(0, 0.5, num_rows))
    highs = closes + 0.5
    lows = closes - 0.5
    opens = closes - 0.1
    volumes = np.full(num_rows, 10.0)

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


def create_sample_experiment_config(exp_id: str = "EXP-TEST-001") -> ExperimentConfig:
    """Helper to create a valid ExperimentConfig for testing."""
    return ExperimentConfig(
        experiment_id=exp_id,
        researcher="Quant Research",
        dataset=DatasetConfig(
            symbol="BTC-USDT",
            timeframe=TimeFrame.MINUTE_1,
            source_uri="memory://test.parquet",
            start_date=datetime(2025, 1, 1, tzinfo=UTC),
            end_date=datetime(2025, 1, 2, tzinfo=UTC),
        ),
        feature_pipeline=FeatureConfig(
            transformers=[
                TransformerConfig(name="RollingZScoreTransformer", parameters={"window": 20}),
                TransformerConfig(name="RollingVolatilityTransformer", parameters={"window": 10}),
            ]
        ),
        strategy=StrategyConfig(
            class_name="MeanReversionStrategy",
            parameters={"zscore_col": "zscore_20", "entry_threshold": 2.0},
        ),
        simulation=SimulationConfig(initial_capital=100000.0),
        validation=ValidationConfig(mode="statistical", benchmark_sharpe=0.0),
    )


class TestExperimentOrchestrator:
    """Unit test suite verifying ExperimentOrchestrator capabilities."""

    def test_end_to_end_experiment_orchestration(self) -> None:
        """Verify complete research experiment execution lifecycle."""
        orchestrator = ExperimentOrchestrator()
        config = create_sample_experiment_config("EXP-E2E-001")
        data_table = create_sample_market_table(150)

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=tmp_dir)

            assert isinstance(result, ExperimentResult)
            assert result.experiment_id == "EXP-E2E-001"
            assert result.execution_time > 0.0

            # Verify Metadata Completeness
            assert result.dataset_metadata["num_rows"] == 150
            assert result.dataset_metadata["symbol"] == "BTC-USDT"
            assert len(result.feature_metadata["generated_features"]) > 0
            assert result.feature_metadata["audit_leakage_passed"] is True

            # Verify Summaries & Performance Metrics
            assert "total_return" in result.performance_metrics
            assert "sharpe_ratio" in result.performance_metrics
            assert "max_drawdown" in result.performance_metrics
            assert "mode" in result.validation_summary
            assert "initial_capital" in result.simulation_summary

            # Verify Artifact Locations & SHA256 Hashes
            assert len(result.artifact_locations) >= 4
            assert len(result.sha256_hashes) == len(result.artifact_locations)
            for path_str, sha_hash in result.sha256_hashes.items():
                assert Path(path_str).exists()
                assert len(sha_hash) == 64

    def test_deterministic_execution_invariant(self) -> None:
        """Verify identical input configuration and data produce bit-for-bit identical metrics."""
        orchestrator = ExperimentOrchestrator()
        config = create_sample_experiment_config("EXP-DET-001")
        data_table = create_sample_market_table(100)

        with tempfile.TemporaryDirectory() as tmp_dir1, tempfile.TemporaryDirectory() as tmp_dir2:
            res1 = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=tmp_dir1)
            res2 = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=tmp_dir2)

            assert res1.performance_metrics["total_return"] == res2.performance_metrics["total_return"]
            assert res1.performance_metrics["sharpe_ratio"] == res2.performance_metrics["sharpe_ratio"]
            assert res1.performance_metrics["max_drawdown"] == res2.performance_metrics["max_drawdown"]
            assert res1.simulation_summary["ending_equity"] == res2.simulation_summary["ending_equity"]

    def test_configuration_immutability(self) -> None:
        """Verify modifying returned ExperimentResult configuration dictionary does not mutate original config."""
        orchestrator = ExperimentOrchestrator()
        config = create_sample_experiment_config("EXP-IMMUT-001")
        data_table = create_sample_market_table(60)

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=tmp_dir)

            result_config_dict = result.configuration
            result_config_dict["experiment_id"] = "MUTATED"

            assert config.experiment_id == "EXP-IMMUT-001"
            assert result.experiment_id == "EXP-IMMUT-001"

    def test_failure_propagation(self) -> None:
        """Verify orchestration pipeline raises AthenaEngineError on unregistered components."""
        orchestrator = ExperimentOrchestrator()

        invalid_config = ExperimentConfig(
            experiment_id="EXP-FAIL-001",
            researcher="Quant Research",
            dataset=DatasetConfig(
                symbol="BTC-USDT",
                timeframe=TimeFrame.MINUTE_1,
                source_uri="memory://test.parquet",
                start_date=datetime(2025, 1, 1, tzinfo=UTC),
                end_date=datetime(2025, 1, 2, tzinfo=UTC),
            ),
            feature_pipeline=FeatureConfig(
                transformers=[TransformerConfig(name="non_existent_feature", parameters={})]
            ),
            strategy=StrategyConfig(class_name="MeanReversionStrategy", parameters={}),
            simulation=SimulationConfig(initial_capital=100000.0),
            validation=ValidationConfig(mode="statistical"),
        )

        data_table = create_sample_market_table(60)

        with tempfile.TemporaryDirectory() as tmp_dir:
            with pytest.raises(AthenaEngineError) as exc_info:
                orchestrator.run_experiment(config=invalid_config, data_table=data_table, artifacts_dir=tmp_dir)

            assert "Step 3 (Feature Engineering) failed" in str(exc_info.value)

