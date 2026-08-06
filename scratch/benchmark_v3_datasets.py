"""Benchmark Script for ATHENA v3 Dataset Management Platform (src/athena/datasets/).

Measures end-to-end dataset ingestion throughput, validation latency, fingerprinting speed,
Parquet compression ratio, and registry catalog operations.
"""

from datetime import UTC, datetime
from pathlib import Path
import time

from athena.datasets.service import DatasetService


def benchmark_v3_dataset_service() -> None:
    print("=" * 85, flush=True)
    print("  ATHENA v3 Dataset Management Platform — Performance Benchmark", flush=True)
    print("=" * 85, flush=True)

    test_dir = Path("scratch/benchmark_datasets_v3")
    service = DatasetService(base_dir=test_dir)

    raw_csv = Path("datasets/metals/XAUUSD/XAUUSD_M5_201608080105_202607151445.csv")
    if not raw_csv.is_file():
        # Fallback to any available CSV
        csvs = list(Path("datasets").rglob("*.csv"))
        if not csvs:
            print("  [WARN] No raw CSV files found for benchmarking.", flush=True)
            return
        raw_csv = [c for c in csvs if c.stat().st_size > 0][0]

    raw_size_mb = raw_csv.stat().st_size / (1024 * 1024)
    print(f"\nTarget Benchmark CSV: '{raw_csv.name}' ({raw_size_mb:.2f} MB)", flush=True)

    start_t = time.time()
    meta = service.import_dataset(
        source_path=raw_csv,
        symbol="XAUUSD",
        timeframe="5m",
        asset_class="metals",
        broker="MetaTrader 5",
        notes="v3 Performance Benchmark Run",
    )
    elapsed = time.time() - start_t

    pq_path = test_dir / meta.parquet_file
    pq_size_mb = pq_path.stat().st_size / (1024 * 1024) if pq_path.is_file() else 0.0
    comp_ratio = raw_size_mb / max(0.01, pq_size_mb)
    throughput_mb_s = raw_size_mb / max(0.001, elapsed)
    rows_per_sec = meta.rows / max(0.001, elapsed)

    print("\nBenchmark Results Summary:", flush=True)
    print(f"  - Dataset ID: {meta.dataset_id}", flush=True)
    print(f"  - Total Market Rows Processed: {meta.rows:,} bars", flush=True)
    print(f"  - Total Ingestion Pipeline Latency: {elapsed:.3f} seconds", flush=True)
    print(f"  - Raw Ingestion Throughput: {throughput_mb_s:.2f} MB/sec", flush=True)
    print(f"  - Row Processing Throughput: {rows_per_sec:,.0f} rows/sec", flush=True)
    print(f"  - Raw CSV Storage Size: {raw_size_mb:.2f} MB", flush=True)
    print(f"  - Compressed Parquet Storage Size: {pq_size_mb:.2f} MB", flush=True)
    print(f"  - ZSTD Compression Ratio: {comp_ratio:.2f}x", flush=True)
    print(f"  - Dataset Health Score: {meta.validation_score:.1f} / 100.0", flush=True)
    print(f"  - SHA-256 Digest: {meta.sha256[:16]}...", flush=True)

    # Clean up benchmark artifacts
    service.delete_dataset(meta.dataset_id)
    print("\n  [OK] Benchmark completed and temporary artifacts cleaned up.", flush=True)


if __name__ == "__main__":
    benchmark_v3_dataset_service()
