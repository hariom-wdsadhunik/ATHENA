"""Benchmark script for ATHENA v2 Research Catalog Engine (ENG-14).

Executes performance benchmarking over 1,000 synthetic experiment records across
registration, indexing, multi-metric filtering, side-by-side comparison, Pareto ranking,
duplicate detection, and Markdown/JSON exporting.
"""

import json
import random
import time
from pathlib import Path

from athena.catalog import (
    CatalogExporter,
    DuplicateDetectionEngine,
    ExperimentCatalog,
    ExperimentComparisonEngine,
    ExperimentRankingEngine,
    ExperimentRecord,
    ExperimentRegistry,
)


def generate_synthetic_records(count: int = 1000) -> list[ExperimentRecord]:
    symbols = ["BTC-USDT", "ETH-USDT", "SOL-USDT", "AVAX-USDT"]
    strategies = ["MeanReversionStrategy", "TrendFollowingStrategy"]
    records: list[ExperimentRecord] = []

    for i in range(count):
        exp_id = f"EXP_{i:04d}"
        sym = random.choice(symbols)
        strat = random.choice(strategies)
        sharpe = random.gauss(1.5, 0.8)
        mdd = -abs(random.gauss(0.15, 0.08))
        cagr = random.gauss(0.25, 0.15)
        win_rate = random.uniform(0.40, 0.65)
        psr = random.uniform(0.70, 0.99)
        sig = 1.0 if psr >= 0.90 else 0.0

        rec = ExperimentRecord(
            experiment_id=exp_id,
            timestamp_utc="2026-08-03T10:00:00Z",
            symbol=sym,
            timeframe="1h",
            strategy_name=strat,
            strategy_params={"param_a": i % 5, "param_b": random.uniform(1.0, 5.0)},
            validation_method="combinatorial_purged_cv",
            execution_time_seconds=random.uniform(0.5, 3.0),
            git_commit_hash="a0dd21c",
            dataset_sha256=f"data_hash_{i % 20}",
            config_sha256=f"config_hash_{i % 50}",
            metrics={
                "sharpe_ratio": float(sharpe),
                "max_drawdown": float(mdd),
                "cagr": float(cagr),
                "win_rate": float(win_rate),
                "probabilistic_sharpe_ratio": float(psr),
                "is_statistically_significant": sig,
            },
            tags=[sym.lower(), strat.lower()],
        )
        records.append(rec)
    return records


def run_catalog_benchmark() -> dict[str, float]:
    print("=" * 80)
    print("ATHENA v2 Research Catalog Benchmark Suite (1,000 Experiments)")
    print("=" * 80)

    # 1. Record Generation
    records = generate_synthetic_records(1000)
    print(f"Generated {len(records)} synthetic experiment records.")

    # 2. Registration & Persistence Benchmark
    reg_file = Path("artifacts/scratch_benchmark_registry.json")
    registry = ExperimentRegistry(registry_file=reg_file)
    registry.clear()

    t0 = time.perf_counter()
    for rec in records:
        registry.register(rec)
    t_register = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Registration of 1,000 records: {t_register:.2f} ms")

    t0 = time.perf_counter()
    registry.save()
    t_save = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Disk Serialization (save): {t_save:.2f} ms")

    t0 = time.perf_counter()
    registry.load()
    t_load = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Disk Deserialization (load): {t_load:.2f} ms")

    # 3. Search & Filter Benchmark
    catalog = ExperimentCatalog(registry=registry)

    t0 = time.perf_counter()
    filtered_results = catalog.filter(symbol="BTC-USDT", min_sharpe=1.5, is_statistically_significant=True)
    t_filter = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Multi-Criteria Filter (1,000 records -> {len(filtered_results)} matches): {t_filter:.2f} ms")

    t0 = time.perf_counter()
    sorted_results = catalog.sort(by="sharpe_ratio", ascending=False)
    t_sort = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Sorting 1,000 records by Sharpe Ratio: {t_sort:.2f} ms")

    # 4. Side-by-Side Comparison Engine Benchmark
    comp_engine = ExperimentComparisonEngine()
    t0 = time.perf_counter()
    _ = comp_engine.compare(sorted_results[:50])
    t_compare = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Comparing top 50 experiments side-by-side: {t_compare:.2f} ms")

    # 5. Ranking & Pareto Frontier Benchmark
    rank_engine = ExperimentRankingEngine()
    t0 = time.perf_counter()
    ranking_res = rank_engine.rank(records)
    t_rank = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Composite & Pareto Ranking (1,000 records -> {len(ranking_res.pareto_efficient_ids)} Pareto efficient): {t_rank:.2f} ms")

    # 6. Duplicate Detection Benchmark
    dup_engine = DuplicateDetectionEngine()
    t0 = time.perf_counter()
    duplicates = dup_engine.find_duplicates(records[:200])  # Pairwise check on 200 items (19,900 pairs)
    t_dup = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Duplicate Detection (200 records / 19,900 pairs -> {len(duplicates)} matches): {t_dup:.2f} ms")

    # 7. Exporter Benchmark
    t0 = time.perf_counter()
    _ = CatalogExporter.records_to_markdown(records[:100])
    t_export_md = (time.perf_counter() - t0) * 1000.0  # ms
    print(f"[Benchmark] Markdown Export (100 records): {t_export_md:.2f} ms")

    # Cleanup temporary registry benchmark file
    if reg_file.exists():
        reg_file.unlink()

    results = {
        "t_register_ms": t_register,
        "t_save_ms": t_save,
        "t_load_ms": t_load,
        "t_filter_ms": t_filter,
        "t_sort_ms": t_sort,
        "t_compare_ms": t_compare,
        "t_rank_ms": t_rank,
        "t_dup_ms": t_dup,
        "t_export_md_ms": t_export_md,
    }

    # Save benchmark metrics artifact
    bench_out = Path("artifacts/benchmark_catalog_results.json")
    bench_out.parent.mkdir(parents=True, exist_ok=True)
    with open(bench_out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("=" * 80)
    print("Catalog Benchmark Completed Successfully.")
    print("=" * 80)

    return results


if __name__ == "__main__":
    run_catalog_benchmark()
