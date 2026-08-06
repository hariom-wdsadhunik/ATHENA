"""Benchmark suite for ATHENA AI Research Scientist (ENG-19).

Measures latency for:
  1. EvidenceRetriever.search_evidence()
  2. InformationGainEstimator.estimate_information_gain()
  3. BayesianResearchPlanner.create_plan()
  4. ScientistRecommender.recommend_proposals()
  5. CitationEngine.extract_and_validate_citations()
  6. ResearchReasoningEngine.ask() full Q&A pipeline

Target thresholds:
  - Evidence retrieval (100 records): < 5 ms
  - Information Gain estimation:     < 1 ms
  - Bayesian research planning:       < 5 ms
  - Experiment recommendation:       < 5 ms
  - Citation audit:                  < 2 ms
  - Full Q&A pipeline execution:     < 50 ms
"""

import statistics
import time

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.scientist.citation.engine import CitationEngine
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import ScientistQuery
from athena.scientist.reasoning.bayesian_planner import BayesianResearchPlanner
from athena.scientist.reasoning.engine import ResearchReasoningEngine
from athena.scientist.reasoning.information_gain import InformationGainEstimator
from athena.scientist.reasoning.recommender import ScientistRecommender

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
    print("  ATHENA AI Research Scientist — ENG-19 Benchmark Suite")
    print("=" * 80)

    records = _make_records(100)
    registry = ExperimentRegistry()
    for r in records:
        registry.register(r)
    catalog = ExperimentCatalog(registry=registry)

    # 1. Evidence Retrieval
    print("\n[1] Evidence Retrieval (100 records catalog)")
    retriever = EvidenceRetriever(catalog=catalog)
    bench("EvidenceRetriever.search_evidence()", lambda: retriever.search_evidence(min_dsr=0.90))

    # 2. Information Gain Estimator
    print("\n[2] Information Gain Estimation")
    ig_estimator = InformationGainEstimator()
    bench(
        "InformationGainEstimator.estimate_information_gain()",
        lambda: ig_estimator.estimate_information_gain(
            "PROP_BENCH", "MeanReversionStrategy", "window", list(range(10, 100))
        ),
    )

    # 3. Bayesian Research Planner
    print("\n[3] Bayesian Research Planning")
    planner = BayesianResearchPlanner()
    bench(
        "BayesianResearchPlanner.create_plan()",
        lambda: planner.create_plan(
            "BenchPlan", "MeanReversionStrategy", "BTCUSDT", "1m", {"window": list(range(10, 50))}
        ),
    )

    # 4. Scientist Recommender
    print("\n[4] Zero-Hallucination Experiment Recommendation")
    recommender = ScientistRecommender(catalog=catalog)
    bench("ScientistRecommender.recommend_proposals()", lambda: recommender.recommend_proposals(limit=5))

    # 5. Citation Engine Audit
    print("\n[5] Citation Engine Verification & Audit")
    citation_engine = CitationEngine(catalog=catalog)
    sample_text = "Analysis [EXP_0001] shows strong alpha, supported by [EXP_0002] and [EXP_0003]."
    bench("CitationEngine.extract_and_validate_citations()", lambda: citation_engine.extract_and_validate_citations(sample_text))

    # 6. Full Q&A Engine Pipeline
    print("\n[6] Full Q&A Pipeline Execution (ResearchReasoningEngine.ask)")
    engine = ResearchReasoningEngine(catalog=catalog)
    query = ScientistQuery(query_text="Why does MeanReversionStrategy achieve high DSR?")
    bench("ResearchReasoningEngine.ask() full pipeline", lambda: engine.ask(query))

    print("\n" + "=" * 80)
    print("  All benchmarks completed successfully.")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
