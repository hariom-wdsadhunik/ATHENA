"""Latency and Throughput Benchmark Suite for ATHENA Workspace Server (ENG-16)."""

import time
from pathlib import Path

from fastapi.testclient import TestClient

from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context


def setup_benchmark_catalog(tmp_path: Path, count: int = 200) -> TestClient:
    """Populate benchmark catalog with N experiments and return TestClient."""
    reset_workspace_context()
    registry_file = tmp_path / "artifacts" / "catalog" / "registry.json"
    registry_file.parent.mkdir(parents=True, exist_ok=True)
    registry = ExperimentRegistry(registry_file=registry_file)

    for i in range(count):
        rec = ExperimentRecord(
            experiment_id=f"EXP_BENCH_WORK_{i:04d}",
            timestamp_utc="2026-08-03T12:00:00Z",
            symbol="BTC-USDT" if i % 2 == 0 else "ETH-USDT",
            timeframe="1h",
            strategy_name="MeanReversionStrategy" if i % 3 == 0 else "TrendFollowingStrategy",
            strategy_params={"window": 10 + i, "z_threshold": 1.5 + (i % 5) * 0.1},
            validation_method="combinatorial_purged_cv",
            execution_time_seconds=0.5 + (i % 10) * 0.1,
            git_commit_hash="a0dd21c",
            dataset_sha256=f"sha_data_{i:04d}",
            config_sha256=f"sha_cfg_{i:04d}",
            metrics={
                "total_return": 0.1 + (i % 50) * 0.01,
                "cagr": 0.15 + (i % 40) * 0.01,
                "sharpe_ratio": 1.0 + (i % 30) * 0.05,
                "max_drawdown": -0.20 + (i % 15) * 0.01,
                "probabilistic_sharpe_ratio": 0.85 + (i % 10) * 0.01,
                "deflated_sharpe_ratio": 0.80 + (i % 10) * 0.01,
            },
            tags=["benchmark"],
        )
        registry.register(rec)

    registry.save()
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def run_workspace_benchmarks() -> None:
    """Execute latency benchmark suite for workspace REST API routes."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        print("=" * 80)
        print("ATHENA v2 Interactive Research Workspace API Benchmark Suite")
        print("=" * 80)

        client = setup_benchmark_catalog(tmp_path=tmp_path, count=200)

        # 1. Benchmark Catalog Query & Search
        t0 = time.perf_counter()
        resp1 = client.get("/api/v1/catalog/records?symbol=BTC-USDT&limit=100")
        t1 = time.perf_counter()
        lat_records = (t1 - t0) * 1000.0
        assert resp1.status_code == 200
        print(f"[Benchmark] Catalog Search & Filter (200 records -> 100 matches): {lat_records:.2f} ms")

        # 2. Benchmark Side-by-Side Comparison
        t0 = time.perf_counter()
        resp2 = client.post("/api/v1/catalog/compare", json={"experiment_ids": ["EXP_BENCH_WORK_0000", "EXP_BENCH_WORK_0001", "EXP_BENCH_WORK_0002"]})
        t1 = time.perf_counter()
        lat_compare = (t1 - t0) * 1000.0
        if resp2.status_code != 200:
            print(f"Compare failed ({resp2.status_code}): {resp2.text}")
        assert resp2.status_code == 200
        print(f"[Benchmark] Side-by-Side Comparison (3 experiments): {lat_compare:.2f} ms")

        # 3. Benchmark Pareto Frontier Calculation
        t0 = time.perf_counter()
        resp3 = client.get("/api/v1/catalog/pareto")
        t1 = time.perf_counter()
        lat_pareto = (t1 - t0) * 1000.0
        assert resp3.status_code == 200
        print(f"[Benchmark] Pareto Frontier Calculation (200 records): {lat_pareto:.2f} ms")

        # 4. Benchmark Statistical Leaderboard Generation
        t0 = time.perf_counter()
        resp4 = client.get("/api/v1/intelligence/leaderboard?limit=50")
        t1 = time.perf_counter()
        lat_leaderboard = (t1 - t0) * 1000.0
        assert resp4.status_code == 200
        print(f"[Benchmark] Statistical Leaderboard Build (200 records): {lat_leaderboard:.2f} ms")

        # 5. Benchmark Feature Importance Response
        t0 = time.perf_counter()
        resp5 = client.get("/api/v1/intelligence/importance/EXP_BENCH_WORK_0001")
        t1 = time.perf_counter()
        lat_importance = (t1 - t0) * 1000.0
        assert resp5.status_code == 200
        print(f"[Benchmark] Feature Importance Route: {lat_importance:.2f} ms")

        print("=" * 80)
        print("Workspace API Benchmark Completed Successfully.")
        print("=" * 80)


if __name__ == "__main__":
    run_workspace_benchmarks()
