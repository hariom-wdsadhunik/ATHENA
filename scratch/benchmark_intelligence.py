"""Benchmark script for ATHENA v2 Research Intelligence & Alpha Discovery Engine (ENG-15).

Executes performance benchmarking over feature importance, parameter sensitivity sweeps,
regime robustness probing, auto-hypothesis generation, and leaderboard creation.
"""

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa

from athena.catalog import ExperimentCatalog, ExperimentRecord, ExperimentRegistry
from athena.config import ExperimentConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.intelligence import (
    ExperimentRecommender,
    HypothesisGenerator,
    MarketRegimeRobustnessEngine,
    ParameterSensitivityEngine,
    PermutationImportanceEngine,
    ResearchLeaderboard,
)
from athena.orchestrator import ExperimentOrchestrator


def generate_benchmark_market_data(num_rows: int = 1000) -> pa.Table:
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


def run_intelligence_benchmark() -> dict[str, float]:
    print("=" * 80)
    print("ATHENA v2 Research Intelligence Benchmark Suite")
    print("=" * 80)

    data_table = generate_benchmark_market_data(1000)
    config = ExperimentConfig.model_validate(
        {
            "experiment_id": "EXP_BENCH_INTEL",
            "description": "Research Intelligence Benchmark Config",
            "researcher": "QuantResearcher",
            "dataset": {
                "source_uri": "scratch/demo.parquet",
                "symbol": "BTC-USDT",
                "start_date": "2025-01-01T00:00:00Z",
                "end_date": "2025-01-02T00:00:00Z",
                "timeframe": "1h",
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "RollingVolatilityTransformer", "parameters": {"window": 10}},
                    {"name": "RSIFeatureTransformer", "parameters": {"period": 14}},
                ]
            },
            "strategy": {
                "class_name": "MeanReversionStrategy",
                "parameters": {"zscore_col": "vol_std_10", "entry_threshold": 1.5},
            },
            "simulation": {"initial_capital": 100000.0},
            "validation": {"mode": "cpcv"},
        }
    )

    orchestrator = ExperimentOrchestrator()

    # 1. Permutation Feature Importance Benchmark
    t0 = time.perf_counter()
    perm_engine = PermutationImportanceEngine(num_permutations=3, seed=42)
    fi_res = perm_engine.compute_importance(orchestrator, config, data_table)
    t_perm = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Permutation Feature Importance ({len(fi_res.feature_names)} features, 3 passes): {t_perm:.2f} ms")

    # 2. Parameter Sensitivity Sweep Benchmark
    t0 = time.perf_counter()
    sens_engine = ParameterSensitivityEngine(perturbation_pct=0.20, steps=5)
    sens_curve = sens_engine.evaluate_sensitivity(orchestrator, config, data_table, target_param="entry_threshold")
    t_sens = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Parameter Sensitivity Sweep (5 points): {t_sens:.2f} ms (Stability={sens_curve.stability_score:.4f})")

    # 3. Market Regime Robustness Benchmark
    t0 = time.perf_counter()
    rob_engine = MarketRegimeRobustnessEngine(noise_std_pct=0.005, seed=42)
    rob_res = rob_engine.evaluate_robustness(orchestrator, config, data_table)
    t_rob = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Market Regime Noise Robustness Prober: {t_rob:.2f} ms (Robustness={rob_res.robustness_score:.4f})")

    # Setup Catalog for Discovery Benchmark
    reg_file = Path("artifacts/scratch_intel_registry.json")
    registry = ExperimentRegistry(registry_file=reg_file)
    registry.clear()

    for i in range(100):
        registry.register(
            ExperimentRecord(
                experiment_id=f"EXP_BENCH_{i:03d}",
                timestamp_utc="2026-08-03T10:00:00Z",
                symbol="BTC-USDT",
                timeframe="1h",
                strategy_name="MeanReversionStrategy",
                strategy_params={"zscore_col": "vol_std_10", "entry_threshold": round(1.0 + 0.01 * i, 2)},
                validation_method="cpcv",
                execution_time_seconds=1.0,
                git_commit_hash="a0dd21c",
                dataset_sha256="sha_data",
                config_sha256=f"sha_cfg_{i}",
                metrics={
                    "sharpe_ratio": float(1.0 + 0.01 * i),
                    "probabilistic_sharpe_ratio": float(0.80 + 0.001 * i),
                    "deflated_sharpe_ratio": float(0.75 + 0.001 * i),
                    "is_statistically_significant": 1.0 if i > 50 else 0.0,
                },
                tags=["crypto"],
            )
        )
    catalog = ExperimentCatalog(registry=registry)

    # 4. Auto-Hypothesis Generation Benchmark
    t0 = time.perf_counter()
    gen = HypothesisGenerator()
    hypotheses = gen.generate_hypotheses(catalog=catalog, target_symbol="BTC-USDT", top_k=5)
    t_gen = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Auto-Hypothesis Generation (100 catalog records -> {len(hypotheses)} hypotheses): {t_gen:.2f} ms")

    # 5. Recommendation Engine Benchmark
    t0 = time.perf_counter()
    recommender = ExperimentRecommender(hypothesis_generator=gen)
    _ = recommender.recommend_experiments(catalog=catalog, target_symbol="BTC-USDT", budget=3)
    t_rec = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Experiment Recommendation Plan Generation: {t_rec:.2f} ms")

    # 6. Statistical Leaderboard Benchmark
    t0 = time.perf_counter()
    leaderboard_engine = ResearchLeaderboard()
    leaderboard = leaderboard_engine.build_leaderboard(catalog=catalog)
    t_lead = (time.perf_counter() - t0) * 1000.0
    print(f"[Benchmark] Statistical Leaderboard Build (100 records -> {len(leaderboard)} entries): {t_lead:.2f} ms")

    if reg_file.exists():
        reg_file.unlink()

    results = {
        "t_perm_importance_ms": t_perm,
        "t_param_sensitivity_ms": t_sens,
        "t_regime_robustness_ms": t_rob,
        "t_auto_hypothesis_ms": t_gen,
        "t_recommendation_plan_ms": t_rec,
        "t_leaderboard_ms": t_lead,
    }

    out_file = Path("artifacts/benchmark_intelligence_results.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("=" * 80)
    print("Research Intelligence Benchmark Completed Successfully.")
    print("=" * 80)

    return results


if __name__ == "__main__":
    run_intelligence_benchmark()
