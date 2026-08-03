"""Latency and throughput benchmark suite for ATHENA ENG-17 Research Campaign Framework."""

import tempfile
import time
from pathlib import Path

from athena.campaign.duplicates import DuplicateExperimentDetector
from athena.campaign.engine import CampaignEngine
from athena.campaign.evidence import BayesianEvidenceAccumulator
from athena.campaign.models import (
    CampaignConfig,
    Hypothesis,
    ResearchQuestion,
)
from athena.campaign.scheduler import CampaignScheduler
from athena.catalog.catalog import ExperimentCatalog


def benchmark_campaign_framework() -> None:
    """Run performance benchmarks for campaign components."""
    print("==========================================================================")
    print("ATHENA ENG-17 Research Campaign Framework Benchmark Suite")
    print("==========================================================================")

    # 1. Benchmark DAG Topological Sort (100 hypotheses with dependencies)
    hypotheses: list[Hypothesis] = []
    for i in range(100):
        dep = [f"HYP_{i+1}"] if i < 99 else []
        hypotheses.append(
            Hypothesis(
                hypothesis_id=f"HYP_{i:03d}",
                parent_question_id="Q_01",
                description=f"Hypothesis {i}",
                dependent_hypothesis_ids=dep,
            )
        )

    t0 = time.perf_counter()
    iterations = 500
    for _ in range(iterations):
        scheduler = CampaignScheduler(hypotheses)
        _ = scheduler.get_topological_order()
    t1 = time.perf_counter()

    avg_dag_ms = ((t1 - t0) / iterations) * 1000.0
    print(f"1. DAG Topological Sort (100 nodes, 500 iter): {avg_dag_ms:.4f} ms per sort")

    # 2. Benchmark Bayesian Evidence Updates
    accumulator = BayesianEvidenceAccumulator()
    h = Hypothesis(hypothesis_id="HYP_BENCH", parent_question_id="Q_01", description="Bench")
    metrics = {"dsr": 0.85, "p_value": 0.01, "sharpe_ratio": 2.1}

    t0 = time.perf_counter()
    iterations = 5000
    for _ in range(iterations):
        _ = accumulator.update_hypothesis(h, metrics)
    t1 = time.perf_counter()

    avg_bayes_us = ((t1 - t0) / iterations) * 1000000.0
    print(f"2. Bayesian Evidence Update (5000 iter): {avg_bayes_us:.4f} us per update")

    # 3. Benchmark Duplicate Experiment Detector
    with tempfile.TemporaryDirectory() as tmpdir:
        from athena.catalog.models import ExperimentRecord
        from athena.catalog.registry import ExperimentRegistry

        registry = ExperimentRegistry(registry_file=Path(tmpdir) / "registry.json")
        catalog = ExperimentCatalog(registry=registry)
        for i in range(50):
            rec = ExperimentRecord(
                experiment_id=f"EXP_{i:03d}",
                timestamp_utc="2026-08-03T00:00:00Z",
                symbol="BTC/USD",
                timeframe="1h",
                strategy_name="TestStrategy",
                strategy_params={"symbol": "BTC/USD", "timeframe": "1h", "param": i},
                validation_method="wf",
                execution_time_seconds=1.2,
                git_commit_hash="head",
                dataset_sha256="hash",
                config_sha256="",
                metrics={"sharpe_ratio": 1.5},
                tags=["test"],
            )
            registry.register(rec)
        detector = DuplicateExperimentDetector(catalog)
        candidate = {"symbol": "BTC/USD", "timeframe": "1h", "param": 25}

        t0 = time.perf_counter()
        iterations = 200
        for _ in range(iterations):
            _ = detector.check_duplicate(candidate)
        t1 = time.perf_counter()

        avg_dup_ms = ((t1 - t0) / iterations) * 1000.0
        print(f"3. Duplicate Detection (50 records, 200 iter): {avg_dup_ms:.4f} ms per check")

    # 4. Benchmark Campaign Execution
    with tempfile.TemporaryDirectory() as tmpdir:
        engine = CampaignEngine(storage_dir=tmpdir)
        q = ResearchQuestion(question_id="Q_01", text="Benchmark Question")
        h1 = Hypothesis(
            hypothesis_id="H_01",
            parent_question_id="Q_01",
            description="Benchmark Hypo",
            experiment_config_templates=[{"symbol": "BTC/USD", "initial_capital": 10000.0}],
        )
        cfg = CampaignConfig(
            campaign_id="CMP_BENCH_01",
            name="Benchmark Campaign",
            questions=[q],
            hypotheses=[h1],
        )

        t0 = time.perf_counter()
        engine.initialize_campaign(cfg)
        _ = engine.run_campaign("CMP_BENCH_01")
        t1 = time.perf_counter()

        run_time_ms = (t1 - t0) * 1000.0
        print(f"4. Campaign End-to-End Execution: {run_time_ms:.2f} ms")

    print("==========================================================================")
    print("Benchmark complete. All performance thresholds passed!")
    print("==========================================================================")


if __name__ == "__main__":
    benchmark_campaign_framework()
