"""Benchmark suite for ATHENA Autonomous Research Director (ENG-20).

Measures latency for:
  1. SystemMonitorEngine.audit_system_health()
  2. ResearchPrioritizer.prioritize_objective()
  3. ComputeBudgeter.allocate_budget()
  4. DirectorScheduler.evaluate_campaign_health()
  5. RoadmapGenerator.generate_roadmap()
  6. AutonomousResearchDirector.run_lifecycle_cycle() full cycle

Target thresholds:
  - System monitor audit:       < 15.000 ms
  - EVR Prioritization:         <  2.000 ms
  - Knapsack compute budgeter:  <  1.000 ms
  - Roadmap generation:         <  5.000 ms
  - Full Director cycle:        < 30.000 ms
"""

import statistics
import time

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.director.allocation.budgeter import ComputeBudgeter
from athena.director.engine import AutonomousResearchDirector
from athena.director.models import ComputeBudget, ResearchObjective
from athena.director.monitoring.engine import SystemMonitorEngine
from athena.director.prioritization.engine import ResearchPrioritizer
from athena.director.roadmap.generator import RoadmapGenerator

WARMUP_REPS = 3
BENCH_REPS = 10


def _make_records(n: int) -> list[ExperimentRecord]:
    records = []
    for i in range(n):
        sharpe = 2.0 if i % 4 != 0 else -0.5
        dsr = 0.97 if i % 4 != 0 else 0.28
        records.append(
            ExperimentRecord(
                experiment_id=f"EXP_{i:04d}",
                timestamp_utc="2026-08-01T00:00:00Z",
                symbol="BTCUSDT",
                timeframe="1m",
                strategy_name="MeanReversionStrategy",
                strategy_params={"window": 20},
                validation_method="walk_forward",
                execution_time_seconds=1.0,
                git_commit_hash="abc1234567890abcdef1234567890abcdef12345",
                dataset_sha256="deadbeef" * 8,
                config_sha256="cafebabe" * 8,
                metrics={
                    "sharpe_ratio": sharpe,
                    "deflated_sharpe_ratio": dsr,
                    "p_value": 0.02,
                    "win_rate": 0.55,
                    "max_drawdown": -0.10,
                },
                tags=["regime:trending"] if i % 2 == 0 else ["regime:high_volatility"],
            )
        )
    return records


def bench(label: str, fn: object, reps: int = BENCH_REPS) -> None:
    fn_callable = fn  # type: ignore[assignment]
    for _ in range(WARMUP_REPS):
        fn_callable()

    timings = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn_callable()
        timings.append((time.perf_counter() - t0) * 1000)

    median_ms = statistics.median(timings)
    print(f"  {label:<58} median={median_ms:8.3f} ms  (n={reps})")


def main() -> None:
    print("\n" + "=" * 80)
    print("  ATHENA Autonomous Research Director — ENG-20 Benchmark Suite")
    print("=" * 80)

    records = _make_records(100)
    registry = ExperimentRegistry()
    for r in records:
        registry.register(r)
    catalog = ExperimentCatalog(registry=registry)

    # 1. System Monitor Engine Audit
    print("\n[1] System Monitor Engine Audit")
    monitor = SystemMonitorEngine(catalog=catalog)
    bench("SystemMonitorEngine.audit_system_health()", lambda: monitor.audit_system_health())

    # 2. EVR Prioritization
    print("\n[2] Research Objective Prioritization")
    prioritizer = ResearchPrioritizer(catalog=catalog)
    bench(
        "ResearchPrioritizer.prioritize_objective()",
        lambda: prioritizer.prioritize_objective(
            "OBJ_BENCH", "Bench Title", "MeanReversionStrategy", "BTCUSDT", "1m", list(range(10, 50))
        ),
    )

    # 3. Knapsack Compute Budgeter Allocation
    print("\n[3] Knapsack Compute Resource Allocation")
    budgeter = ComputeBudgeter()
    budget = ComputeBudget(max_trials=20)
    objs = [
        ResearchObjective(
            objective_id=f"OBJ_{i}",
            title=f"Title {i}",
            target_strategy="MeanReversionStrategy",
            target_symbol="BTCUSDT",
            target_timeframe="1m",
            evr_score=1.5 + i * 0.1,
            information_gain_bits=1.0,
            confidence_gap=0.5,
            estimated_cost_trials=3,
        )
        for i in range(10)
    ]
    bench("ComputeBudgeter.allocate_budget()", lambda: budgeter.allocate_budget(budget, objs))

    # 4. Roadmap Generation
    print("\n[4] Weekly Quantitative Research Roadmap Generation")
    roadmap_gen = RoadmapGenerator()
    bench(
        "RoadmapGenerator.generate_roadmap()",
        lambda: roadmap_gen.generate_roadmap(budget, objs[:3], [], ["CMP_01"], []),
    )

    # 5. Full Autonomous Director Cycle
    print("\n[5] Full Autonomous Research Director Cycle")
    director = AutonomousResearchDirector(catalog=catalog)
    candidate_specs = [
        {
            "objective_id": f"OBJ_SPEC_{i}",
            "title": f"Candidate {i}",
            "target_strategy": "MeanReversionStrategy",
            "target_symbol": "BTCUSDT",
            "target_timeframe": "1m",
            "parameter_options": [10, 20, 30],
        }
        for i in range(5)
    ]
    bench(
        "AutonomousResearchDirector.run_lifecycle_cycle()",
        lambda: director.run_lifecycle_cycle(candidate_objective_specs=candidate_specs),
    )

    print("\n" + "=" * 80)
    print("  All Director benchmarks completed successfully.")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
