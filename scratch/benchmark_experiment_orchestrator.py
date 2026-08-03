"""Benchmark script for ExperimentOrchestrator (ENG-11).

Executes end-to-end experiment lifecycle benchmarks and automatically generates
structured JSON benchmark performance metrics under benchmarks/results/.
"""

import json
import platform
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa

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


def generate_benchmark_market_table(num_rows: int = 10000, seed: int = 42) -> pa.Table:
    """Generate clean synthetic PyArrow market table for benchmark workload."""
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


def run_orchestrator_benchmark() -> dict:
    """Run automated benchmark suite for ExperimentOrchestrator."""
    num_rows = 10000
    warmup_runs = 2
    runs = 7
    data_table = generate_benchmark_market_table(num_rows, seed=42)

    config = ExperimentConfig(
        experiment_id="BENCHMARK-EXP-001",
        researcher="Benchmark Engine",
        dataset=DatasetConfig(
            symbol="BTC-USDT",
            timeframe=TimeFrame.MINUTE_1,
            source_uri="memory://benchmark.parquet",
            start_date=datetime(2025, 1, 1, tzinfo=UTC),
            end_date=datetime(2025, 1, 2, tzinfo=UTC),
        ),
        feature_pipeline=FeatureConfig(
            transformers=[
                TransformerConfig(name="RSIFeatureTransformer", parameters={"period": 14}),
                TransformerConfig(name="RollingVolatilityTransformer", parameters={"window": 20}),
                TransformerConfig(name="RollingZScoreTransformer", parameters={"window": 20}),
            ]
        ),
        strategy=StrategyConfig(
            class_name="MeanReversionStrategy",
            parameters={"zscore_col": "zscore_20", "entry_threshold": 2.0},
        ),
        simulation=SimulationConfig(initial_capital=100000.0),
        validation=ValidationConfig(mode="statistical", benchmark_sharpe=0.0),
    )

    orchestrator = ExperimentOrchestrator()
    artifacts_dir = Path("benchmarks/artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    # 1. Execute Warmup Iterations (discard timing)
    print(f"Executing {warmup_runs} warmup iterations...")
    for _w in range(warmup_runs):
        _ = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=artifacts_dir)

    # 2. Execute Timed Benchmark Iterations
    print(f"Executing {runs} timed benchmark iterations...")
    runtimes = []
    last_result = None

    for _r in range(runs):
        t0 = time.perf_counter()
        res = orchestrator.run_experiment(config=config, data_table=data_table, artifacts_dir=artifacts_dir)
        elapsed = time.perf_counter() - t0
        runtimes.append(elapsed)
        last_result = res

    median_runtime = float(np.median(runtimes))
    mean_runtime = float(np.mean(runtimes))
    std_runtime = float(np.std(runtimes))
    min_runtime = float(np.min(runtimes))
    max_runtime = float(np.max(runtimes))
    q75, q25 = np.percentile(runtimes, [75, 25])
    iqr_runtime = float(q75 - q25)

    benchmark_data = {
        "benchmark_name": "ExperimentOrchestrator Performance Benchmark",
        "timestamp": datetime.now(UTC).isoformat(),
        "environment": {
            "python_version": sys.version.split()[0],
            "platform_system": platform.system(),
            "platform_machine": platform.machine(),
            "processor": platform.processor(),
        },
        "workload": {
            "num_rows": num_rows,
            "warmup_runs": warmup_runs,
            "runs": runs,
            "feature_count": 3,
            "strategy": "MeanReversionStrategy",
            "validation_mode": "statistical",
        },
        "timing_metrics_seconds": {
            "median_runtime": median_runtime,
            "mean_runtime": mean_runtime,
            "std_runtime": std_runtime,
            "min_runtime": min_runtime,
            "max_runtime": max_runtime,
            "iqr_runtime": iqr_runtime,
            "runtimes_all_runs": runtimes,
        },
        "experiment_metrics": last_result.performance_metrics if last_result else {},
        "artifact_hashes_sample": list(last_result.sha256_hashes.values()) if last_result else [],
    }

    results_dir = Path("benchmarks/results")
    results_dir.mkdir(parents=True, exist_ok=True)
    json_path = results_dir / "experiment_orchestrator_benchmark.json"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_data, f, indent=2)

    print("Benchmark completed successfully!")
    print(f"JSON Benchmark saved to: {json_path.resolve()}")
    print(f"Median Runtime: {median_runtime:.4f} seconds")
    print(f"Mean Runtime:   {mean_runtime:.4f} seconds")
    return benchmark_data


if __name__ == "__main__":
    run_orchestrator_benchmark()
