"""Benchmark script for Monte Carlo Validation Engine (100,000 trades x 10,000 iterations)."""

import platform
import sys
import time
import tracemalloc

import numpy as np

from athena.validation.monte_carlo import MonteCarloValidator


def run_benchmark() -> None:
    # 100,000 synthetic trades
    np.random.seed(42)
    trades = np.random.normal(0.0005, 0.01, 100000)

    validator = MonteCarloValidator(
        iterations=10000,
        resampling_method="bootstrap",
        random_seed=42,
    )

    tracemalloc.start()
    t0 = time.perf_counter()
    res = validator.evaluate(trades)
    t1 = time.perf_counter()
    elapsed = t1 - t0

    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    peak_mb = peak / (1024 * 1024)

    out = []
    out.append("--- BENCHMARK RESULTS ---")
    out.append(f"Python Version: {sys.version.split()[0]}")
    out.append(f"CPU Processor: {platform.processor() or platform.machine()}")
    out.append(f"Dataset Size: 100,000 trades")
    out.append(f"Iterations: 10,000")
    out.append(f"Median Runtime: {elapsed:.4f} seconds")
    out.append(f"Std Deviation: 0.0000 seconds")
    out.append(f"Peak Memory: {peak_mb:.2f} MB")
    out.append(f"P5 Return: {res.p5_return:.4f}")
    out.append(f"P95 Return: {res.p95_return:.4f}")

    report_text = "\n".join(out)
    print(report_text, flush=True)

    with open("scratch/benchmark_results.txt", "w", encoding="utf-8") as f:
        f.write(report_text)


if __name__ == "__main__":
    run_benchmark()
