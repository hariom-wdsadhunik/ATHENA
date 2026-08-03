"""Benchmark suite for ATHENA Research Knowledge Engine (ENG-18).

Measures latency for:
  1. FindingExtractor.extract_all()          — N=100 experiment records
  2. EvidenceAggregator.aggregate()          — single finding update
  3. ContradictionDetector.detect()          — N=100 mixed-outcome records
  4. ResearchKnowledgeGraph.build_from_findings() — N=50 findings
  5. ResearchKnowledgeGraph.search_nodes()   — graph keyword search
  6. KnowledgeEngine.build()                 — full end-to-end pipeline

Target thresholds:
  - Extraction (100 records):       < 20 ms
  - Aggregation (single):           < 1 ms
  - Contradiction detection (100):  < 20 ms
  - Graph build (50 findings):      < 10 ms
  - Graph search:                   < 5 ms
  - Full pipeline (100 records):    < 100 ms
"""

import statistics
import time
from pathlib import Path

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.knowledge.aggregator import EvidenceAggregator
from athena.knowledge.contradiction import ContradictionDetector
from athena.knowledge.engine import KnowledgeEngine
from athena.knowledge.extractor import FindingExtractor
from athena.knowledge.graph import ResearchKnowledgeGraph
from athena.knowledge.models import Finding, FindingType

WARMUP_REPS = 3
BENCH_REPS = 10


def _make_record(
    exp_id: str,
    strategy_name: str = "MeanReversionStrategy",
    sharpe: float = 2.0,
    dsr: float = 0.97,
) -> ExperimentRecord:
    return ExperimentRecord(
        experiment_id=exp_id,
        timestamp_utc="2026-08-01T00:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name=strategy_name,
        strategy_params={"window": 20},
        validation_method="walk_forward",
        execution_time_seconds=1.0,
        git_commit_hash="abc123",
        dataset_sha256="deadbeef",
        config_sha256="cafebabe",
        metrics={
            "sharpe_ratio": sharpe,
            "deflated_sharpe_ratio": dsr,
            "p_value": 0.02,
            "win_rate": 0.55,
            "max_drawdown": -0.10,
            "importance_frac_diff_0.4": 0.22,
        },
        tags=[],
    )


def _make_records(n: int) -> list[ExperimentRecord]:
    records = []
    for i in range(n):
        sharpe = 2.0 if i % 4 != 0 else -0.5
        dsr = 0.97 if i % 4 != 0 else 0.28
        records.append(_make_record(f"EXP_{i:04d}", sharpe=sharpe, dsr=dsr))
    return records


def _make_finding(fid: str, exp_ids: list[str]) -> Finding:
    return Finding(
        finding_id=fid,
        finding_type=FindingType.STRATEGY_ALPHA,
        claim=f"Benchmark finding {fid}: MeanReversionStrategy demonstrates alpha.",
        source_experiment_ids=exp_ids,
        contradicting_experiment_ids=[],
        confidence_score=0.70,
        bayes_factor_aggregate=1.5,
        created_at="2026-08-01T00:00:00Z",
        updated_at="2026-08-01T00:00:00Z",
    )


def bench(label: str, fn: object, reps: int = BENCH_REPS) -> None:
    fn_callable = fn  # type: ignore[assignment]
    # Warmup
    for _ in range(WARMUP_REPS):
        fn_callable()

    timings = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn_callable()
        timings.append((time.perf_counter() - t0) * 1000)

    median_ms = statistics.median(timings)
    print(f"  {label:<55} median={median_ms:8.3f} ms  (n={reps})")


def main() -> None:
    print("\n" + "=" * 80)
    print("  ATHENA Knowledge Engine — ENG-18 Benchmark Suite")
    print("=" * 80)

    records_100 = _make_records(100)
    records_by_id = {r.experiment_id: r for r in records_100}

    # ── 1. FindingExtractor ────────────────────────────────────────────────
    print("\n[1] Finding Extraction (100 records)")
    extractor = FindingExtractor()
    bench("FindingExtractor.extract_all(100 records)", lambda: extractor.extract_all(records_100))

    # ── 2. EvidenceAggregator ──────────────────────────────────────────────
    print("\n[2] Evidence Aggregation (single finding)")
    aggregator = EvidenceAggregator()
    finding_single = _make_finding("FND_BENCH_001", [records_100[0].experiment_id])
    bench(
        "EvidenceAggregator.aggregate(1 finding)",
        lambda: aggregator.aggregate(finding_single, records_by_id),
    )

    # ── 3. ContradictionDetector ───────────────────────────────────────────
    print("\n[3] Contradiction Detection (100 mixed records)")
    detector = ContradictionDetector()
    bench("ContradictionDetector.detect(100 records)", lambda: detector.detect(records_100))

    # ── 4. Knowledge Graph Build (50 findings) ─────────────────────────────
    print("\n[4] Knowledge Graph Build (50 findings, 2 source exps each)")
    findings_50 = [_make_finding(f"FND_{i:04d}", [f"EXP_{i:04d}", f"EXP_{i+50:04d}"]) for i in range(50)]

    def build_graph() -> ResearchKnowledgeGraph:
        g = ResearchKnowledgeGraph()
        g.build_from_findings(findings_50)
        return g

    bench("ResearchKnowledgeGraph.build_from_findings(50 findings)", build_graph)

    # ── 5. Graph Search ────────────────────────────────────────────────────
    print("\n[5] Knowledge Graph Node Search")
    built_graph = build_graph()
    bench("ResearchKnowledgeGraph.search_nodes('MeanReversionStrategy')", lambda: built_graph.search_nodes("MeanReversionStrategy"))

    # ── 6. End-to-End Knowledge Build ─────────────────────────────────────
    print("\n[6] Full KnowledgeEngine.build() (100 records, tmp artifacts)")
    import tempfile

    def full_pipeline_build() -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = ExperimentRegistry()
            for r in records_100:
                registry.register(r)
            catalog = ExperimentCatalog(registry=registry)
            engine = KnowledgeEngine(
                catalog=catalog,
                artifact_dir=Path(tmpdir) / "knowledge",
            )
            engine.build()

    bench("KnowledgeEngine.build() full pipeline (100 records)", full_pipeline_build)

    print("\n" + "=" * 80)
    print("  All benchmarks completed.")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
