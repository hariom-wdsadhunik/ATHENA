"""Benchmark regression checker for ATHENA v2 quantitative research laboratory.

Compares current execution runtimes against baseline metrics and enforces
configurable regression threshold limits. Exits with status code 1 if threshold is breached.
"""

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Check ATHENA benchmark runtime regressions against baseline.")
    parser.add_argument(
        "--current",
        type=Path,
        default=Path("benchmarks/results/experiment_orchestrator_benchmark.json"),
        help="Path to current benchmark JSON file.",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("benchmarks/results/baseline_benchmark.json"),
        help="Path to baseline benchmark JSON file.",
    )
    parser.add_argument(
        "--max-regression-pct",
        type=float,
        default=50.0,
        help="Maximum allowed percentage increase in median runtime before failing (default: 50.0%%).",
    )
    parser.add_argument(
        "--min-absolute-delta-sec",
        type=float,
        default=0.50,
        help="Minimum absolute runtime increase (in seconds) required to declare statistical failure.",
    )

    args = parser.parse_args()

    current_path: Path = args.current
    baseline_path: Path = args.baseline
    threshold_pct: float = args.max_regression_pct
    min_abs_delta: float = args.min_absolute_delta_sec

    if not current_path.exists():
        print(f"[ERROR] Current benchmark JSON file not found: {current_path}", file=sys.stderr)
        sys.exit(1)

    if not baseline_path.exists():
        print(f"[WARNING] Baseline benchmark JSON file not found at {baseline_path}. Using current run as baseline.")
        sys.exit(0)

    try:
        with open(current_path, encoding="utf-8") as f:
            current_data = json.load(f)

        with open(baseline_path, encoding="utf-8") as f:
            baseline_data = json.load(f)
    except Exception as err:
        print(f"[ERROR] Failed to load benchmark JSON files: {err}", file=sys.stderr)
        sys.exit(1)

    current_median = float(current_data["timing_metrics_seconds"]["median_runtime"])
    baseline_median = float(baseline_data["timing_metrics_seconds"]["median_runtime"])

    if baseline_median <= 0:
        print(f"[WARNING] Invalid baseline median runtime ({baseline_median}s). Skipping regression check.")
        sys.exit(0)

    diff_sec = current_median - baseline_median
    pct_change = (diff_sec / baseline_median) * 100.0

    print("==================================================")
    print("ATHENA STATISTICAL BENCHMARK REGRESSION ANALYSIS")
    print("==================================================")
    print(f"Baseline Median Runtime : {baseline_median:.4f}s ({baseline_path.name})")
    print(f"Current Median Runtime  : {current_median:.4f}s ({current_path.name})")
    print(f"Runtime Change          : {pct_change:+.2f}% ({diff_sec:+.4f}s)")
    print(f"Configured Max Threshold: +{threshold_pct:.2f}% (Min Absolute Noise Floor: +{min_abs_delta:.2f}s)")
    print("--------------------------------------------------")

    # Statistically Defensible Dual-Gate Criteria:
    # A regression is declared IF AND ONLY IF:
    # 1. The relative percentage increase exceeds threshold_pct, AND
    # 2. The absolute runtime increase exceeds min_abs_delta (noise floor).
    if pct_change > threshold_pct:
        if diff_sec > min_abs_delta:
            print(
                f"[FAIL] Statistically meaningful performance regression detected!\n"
                f"  Runtime increase ({pct_change:.2f}%, +{diff_sec:.4f}s) exceeded both "
                f"percentage threshold (+{threshold_pct:.2f}%) and noise floor (+{min_abs_delta:.2f}s).",
                file=sys.stderr,
            )
            sys.exit(1)
        else:
            print(
                f"[INFO] Percentage change (+{pct_change:.2f}%) exceeded threshold (+{threshold_pct:.2f}%), "
                f"but absolute delta (+{diff_sec:.4f}s) is within normal runner variance noise floor (<= {min_abs_delta:.2f}s).\n"
                f"[PASS] Benchmark verification passed within acceptable statistical noise bounds."
            )
            sys.exit(0)

    print("[PASS] Benchmark performance regression check passed within acceptable bounds.")
    sys.exit(0)


if __name__ == "__main__":
    main()
