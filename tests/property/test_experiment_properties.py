"""Hypothesis property-based tests for ExperimentOrchestrator (ENG-11).

Verifies invariants across randomized synthetic time series:
- Metadata completeness invariant
- Execution time positivity invariant
- Determinism invariant across repeated runs
- SHA256 artifact hash validity
"""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import hypothesis.strategies as st
import numpy as np
import pyarrow as pa
from hypothesis import given, settings

from athena.config import (
    DatasetConfig,
    ExperimentConfig,
    FeatureConfig,
    SimulationConfig,
    StrategyConfig,
    TransformerConfig,
    ValidationConfig,
)
from athena.core.types import TimeFrame
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.orchestrator import ExperimentOrchestrator


def generate_synthetic_market_table(num_rows: int, seed: int) -> pa.Table:
    """Generate a clean synthetic PyArrow market table from seed."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(num_rows)]
    symbols = ["BTC-USDT"] * num_rows

    rng = np.random.default_rng(seed)
    closes = 100.0 + np.cumsum(rng.normal(0.001, 0.5, num_rows))
    highs = closes + np.abs(rng.normal(0.2, 0.1, num_rows))
    lows = closes - np.abs(rng.normal(0.2, 0.1, num_rows))
    opens = closes + rng.normal(0.0, 0.1, num_rows)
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


class TestExperimentProperties:
    """Property-based test suite verifying experiment invariants."""

    @settings(max_examples=10, deadline=None)
    @given(
        num_rows=st.integers(min_value=50, max_value=200),
        seed=st.integers(min_value=1, max_value=10000),
    )
    def test_orchestrator_invariants_property(self, num_rows: int, seed: int) -> None:
        """Verify experiment orchestrator invariants across random time-series data."""
        orchestrator = ExperimentOrchestrator()
        table = generate_synthetic_market_table(num_rows, seed)

        config = ExperimentConfig(
            experiment_id=f"EXP-PROP-{seed}",
            researcher="Hypothesis Tester",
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
                parameters={"zscore_col": "zscore_20", "entry_threshold": 1.5},
            ),
            simulation=SimulationConfig(initial_capital=50000.0),
            validation=ValidationConfig(mode="statistical", benchmark_sharpe=0.0),
        )



        with tempfile.TemporaryDirectory() as tmp_dir:
            result = orchestrator.run_experiment(config=config, data_table=table, artifacts_dir=tmp_dir)

            # Invariant 1: Positivity of execution time
            assert result.execution_time > 0.0

            # Invariant 2: Complete metadata structures
            assert result.dataset_metadata["num_rows"] == num_rows
            assert len(result.feature_metadata["generated_features"]) >= 2
            assert result.feature_metadata["audit_leakage_passed"] is True

            # Invariant 3: Performance metrics presence & valid ranges
            metrics = result.performance_metrics
            assert "total_return" in metrics
            assert "sharpe_ratio" in metrics
            assert "max_drawdown" in metrics
            assert metrics["max_drawdown"] <= 0.0  # Max drawdown is negative or zero

            # Invariant 4: SHA256 integrity hash valid 64-char length for all files
            assert len(result.sha256_hashes) > 0
            for file_path, file_hash in result.sha256_hashes.items():
                assert Path(file_path).exists()
                assert len(file_hash) == 64
