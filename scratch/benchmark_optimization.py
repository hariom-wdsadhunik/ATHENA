"""Benchmark script for ENG-14 Hyperparameter Optimization Engine in ATHENA v2."""

import time
from typing import Any

from athena.optimization import GridSearchOptimizer, RandomSearchOptimizer, SearchSpace


def synthetic_objective(params: dict[str, Any]) -> float:
    """Synthetic objective function simulating feature & strategy evaluation workload."""
    x = float(params["window"])
    y = float(params["threshold"])
    z = float(params["multiplier"])
    # Simulate matrix math workload with heavy numpy operations
    _dummy = sum(i * 0.00001 for i in range(1000))
    return -((x - 20) ** 2) - ((y - 2.0) ** 2) - ((z - 1.5) ** 2) + 100.0 + _dummy


def run_benchmarks() -> None:
    print("==================================================================")
    print("ATHENA v2 — Hyperparameter Optimization Engine Benchmark Suite")
    print("==================================================================")

    search_space = {
        "window": list(range(10, 31, 2)),  # 11 values
        "threshold": [1.0, 1.5, 2.0, 2.5, 3.0],  # 5 values
        "multiplier": [0.5, 1.0, 1.5, 2.0],  # 4 values
    }
    space = SearchSpace(search_space)
    total_combinations = space.calculate_total_combinations()
    print(f"Search Space Total Combinations: {total_combinations}")

    # 1. Grid Search Benchmark (Sequential n_jobs=1)
    grid_opt_seq = GridSearchOptimizer(mode="max", n_jobs=1)
    t0 = time.perf_counter()
    res_grid_seq = grid_opt_seq.optimize(synthetic_objective, search_space)
    dt_grid_seq = time.perf_counter() - t0
    print(f"Grid Search (n_jobs=1): {dt_grid_seq:.4f}s | Evaluated: {res_grid_seq.total_trials} | Best Score: {res_grid_seq.best_score:.2f}")

    # 2. Grid Search Benchmark (Parallel n_jobs=4)
    grid_opt_par = GridSearchOptimizer(mode="max", n_jobs=4)
    t0 = time.perf_counter()
    res_grid_par = grid_opt_par.optimize(synthetic_objective, search_space)
    dt_grid_par = time.perf_counter() - t0
    speedup = dt_grid_seq / dt_grid_par if dt_grid_par > 0 else 1.0
    print(f"Grid Search (n_jobs=4): {dt_grid_par:.4f}s | Evaluated: {res_grid_par.total_trials} | Speedup: {speedup:.2f}x")

    # 3. Random Search Benchmark (n_iter=50)
    rand_opt = RandomSearchOptimizer(n_iter=50, mode="max", seed=42)
    t0 = time.perf_counter()
    res_rand = rand_opt.optimize(synthetic_objective, search_space)
    dt_rand = time.perf_counter() - t0
    print(f"Random Search (n_iter=50): {dt_rand:.4f}s | Evaluated: {res_rand.total_trials} | Best Score: {res_rand.best_score:.2f}")

    # 4. Early Stopping Benchmark
    grid_opt_early = GridSearchOptimizer(mode="max", early_stopping_rounds=5, min_delta=0.001)
    t0 = time.perf_counter()
    res_early = grid_opt_early.optimize(synthetic_objective, search_space)
    dt_early = time.perf_counter() - t0
    print(f"Grid Search Early Stop (patience=5): {dt_early:.4f}s | Evaluated: {res_early.total_trials} | Early Stopped: {res_early.metadata['early_stopped']}")

    print("==================================================================")
    print("Benchmark complete!")


if __name__ == "__main__":
    run_benchmarks()
