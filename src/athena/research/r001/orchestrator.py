"""R001 Program Orchestrator Engine for ATHENA — Market Session Structure Research Program.

Coordinates multi-dataset study execution across 14 eligible intraday datasets.
Handles:
  - Mode A: Controlled Synthetic In-Memory Fixtures (for pipeline validation & test suites)
  - Mode B: Real Empirical Corpus (with fail-closed provenance & checksum verification)
  - Family A Confirmatory Aggregation (70 units, Holm FWER alpha = 0.01)
  - Family B Secondary Transition Aggregation (42 units, BH-FDR q* = 0.05)
  - Family C Exploratory & 4-Dimensional Robustness Evaluation
"""

import math
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from athena.research.r001.data_contract import R001DataContract
from athena.research.r001.models import (
    DatasetReference,
    FamilyBTransitionSummary,
    FamilyCResult,
    R001DatasetResult,
    R001DataValidationError,
    R001Error,
    R001FamilyBResult,
    R001StudyResult,
    RobustnessMatrix,
    StatisticalResultStatus,
    TradingDayBlock,
)
from athena.research.r001.provenance import R001ProvenanceVerifier
from athena.research.r001.runner import R001DatasetRunner, R001StudyAggregator
from athena.research.r001.session_builder import SessionBuilder

# 14 Approved Intraday Dataset Specs per R001 Frozen Specification v3.1.0 (Section 3)
FROZEN_R001_DATASET_SPECS: list[dict[str, str]] = [
    {
        "dataset_id": "DS_METALS_XAUUSD_1M_V1",
        "symbol": "XAUUSD",
        "timeframe": "1M",
        "sha256": "7eae14a3fb81820b8be35728369165d5ef769c0d11f67f6775d71a81ecff60ea",
    },
    {
        "dataset_id": "DS_METALS_XAUUSD_5M_V6",
        "symbol": "XAUUSD",
        "timeframe": "5M",
        "sha256": "c72d1a06dea00c10f5bb83ab9f733190df035760882e37f2ca2d7c07b66dfba3",
    },
    {
        "dataset_id": "DS_METALS_XAUUSD_15M_V5",
        "symbol": "XAUUSD",
        "timeframe": "15M",
        "sha256": "394319e7c715dd3b60451a9f37c768aa23e3e707d885a5a7698db25345fb22fa",
    },
    {
        "dataset_id": "DS_METALS_XAUUSD_1H_V5",
        "symbol": "XAUUSD",
        "timeframe": "1H",
        "sha256": "7d8b2c5b832a97f90f23fcfadce87c4a1ebc8065094250269f8fa55490a6f8b9",
    },
    {
        "dataset_id": "DS_METALS_XAUUSD_4H_V5",
        "symbol": "XAUUSD",
        "timeframe": "4H",
        "sha256": "038f69a48af1c556b6b72a08c02c65bc7c5b6b6fa3577d242bbbf6bcaec4cf2e",
    },
    {
        "dataset_id": "DS_FOREX_EURUSD_1M_V3",
        "symbol": "EURUSD",
        "timeframe": "1M",
        "sha256": "9f2c46f78499477ce4d436a53bcbe8673f32c91da65e0640aa9128fbf64f6fe6",
    },
    {
        "dataset_id": "DS_FOREX_EURUSD_5M_V5",
        "symbol": "EURUSD",
        "timeframe": "5M",
        "sha256": "f2e0027976bead5fd9c8646b95ee36746ef31c4f4bdaaa1c7b805461c6b3e839",
    },
    {
        "dataset_id": "DS_FOREX_GBPUSD_5M_V4",
        "symbol": "GBPUSD",
        "timeframe": "5M",
        "sha256": "b63f9f40969272ce1087813aeeef1915f01191550c6b1a77464010a30b91e9b2",
    },
    {
        "dataset_id": "DS_FOREX_GBPUSD_15M_V4",
        "symbol": "GBPUSD",
        "timeframe": "15M",
        "sha256": "96824b9c2c781822830f3a6344aa7d97607ea0dbb091f09bb2db00c43666b3f7",
    },
    {
        "dataset_id": "DS_FOREX_GBPUSD_1H_V4",
        "symbol": "GBPUSD",
        "timeframe": "1H",
        "sha256": "69a3024547bfe2648fb1779774a3f1b4c6e94e218204618e47bf14c8be15e1fe",
    },
    {
        "dataset_id": "DS_FOREX_GBPUSD_4H_V4",
        "symbol": "GBPUSD",
        "timeframe": "4H",
        "sha256": "4dfff57fb2b01e21b7b75ecb084931ea2803b9b9409893952f4a4eb924976735",
    },
    {
        "dataset_id": "DS_FOREX_USDJPY_15M_V4",
        "symbol": "USDJPY",
        "timeframe": "15M",
        "sha256": "fde825af985d431f471e48bc894c25603c4cf7e7db6df5d7b561c28c68a4db96",
    },
    {
        "dataset_id": "DS_FOREX_USDJPY_1H_V4",
        "symbol": "USDJPY",
        "timeframe": "1H",
        "sha256": "484aec74a503ec56a42a037df8c800882e38cbbab08f657a5e8460677a28e75e",
    },
    {
        "dataset_id": "DS_FOREX_USDJPY_4H_V4",
        "symbol": "USDJPY",
        "timeframe": "4H",
        "sha256": "aa4fa2883fa3832b84a9ec046ec9514781498b58406ca06351dd588bb2c2fbfa",
    },
]


def benjamini_hochberg_adjust(p_values: Sequence[float]) -> list[float]:
    """Apply Benjamini-Hochberg (BH) step-up procedure to control False Discovery Rate (FDR).

    Returns adjusted p-values in the original input order.
    """
    m = len(p_values)
    if m == 0:
        return []
    if m == 1:
        raw_val = p_values[0]
        if not math.isfinite(raw_val) or raw_val < 0.0 or raw_val > 1.0:
            raise ValueError(f"Invalid raw p-value: {raw_val}")
        return [raw_val]

    for p in p_values:
        if not math.isfinite(p) or p < 0.0 or p > 1.0:
            raise ValueError(f"Invalid raw p-value for BH adjustment: {p}")

    indexed_p = sorted(enumerate(p_values), key=lambda x: x[1])
    adjusted: list[tuple[int, float]] = [(-1, 0.0)] * m

    cum_min = 1.0
    for rank_from_1 in range(m, 0, -1):
        orig_idx, p_val = indexed_p[rank_from_1 - 1]
        adj_p = min(1.0, max(0.0, float(p_val * m / rank_from_1)))
        cum_min = min(cum_min, adj_p)
        adjusted[rank_from_1 - 1] = (orig_idx, cum_min)

    adjusted.sort(key=lambda x: x[0])
    return [p for _, p in adjusted]


def adjust_family_b_bh(
    transitions: Sequence[FamilyBTransitionSummary],
    q_star: float = 0.05,
    expected_m: int | None = 42,
) -> R001FamilyBResult:
    """Apply Benjamini-Hochberg (BH) step-up FDR adjustment across Family B secondary transitions.

    Enforces:
      1. Fixed family size M (default 42 for Family B, or configured expected_m).
      2. Non-valid units use p=1.0 placeholder for ranking.
      3. Non-valid units (NOT_IMPLEMENTED_PENDING_METHOD_DECISION, INSUFFICIENT_DATA, etc.) cannot reject (is_significant_bh = False).
      4. Monotonic BH step-up adjustment with exact original index remapping.
    """
    m = len(transitions)
    if expected_m is not None and m != expected_m:
        raise ValueError(f"Family B adjustment requires exactly M={expected_m} units, got {m}.")

    if m == 0:
        return R001FamilyBResult(q_star=q_star, total_tests=0, significant_count=0, transitions=[])

    placeholders: list[float] = []
    for t in transitions:
        raw_p = t.p_value_raw
        if not math.isfinite(raw_p) or raw_p < 0.0 or raw_p > 1.0:
            raise ValueError(f"Transition {t.dataset_id} {t.transition_name} has invalid non-finite raw p-value: {raw_p}")
        if t.status == StatisticalResultStatus.VALID:
            placeholders.append(raw_p)
        else:
            placeholders.append(1.0)

    adj_ps = benjamini_hochberg_adjust(placeholders)

    updated: list[FamilyBTransitionSummary] = []
    sig_count = 0
    for t, adj_p in zip(transitions, adj_ps, strict=True):
        is_sig = bool(adj_p <= q_star) if t.status == StatisticalResultStatus.VALID else False

        if is_sig:
            sig_count += 1

        updated.append(
            FamilyBTransitionSummary(
                dataset_id=t.dataset_id,
                transition_name=t.transition_name,
                sample_size_n=t.sample_size_n,
                statistic_value=t.statistic_value,
                p_value_raw=t.p_value_raw,
                p_value_adjusted_bh=adj_p,
                is_significant_bh=is_sig,
                status=t.status,
                metadata=t.metadata,
            )
        )

    return R001FamilyBResult(
        q_star=q_star,
        total_tests=m,
        significant_count=sig_count,
        transitions=updated,
    )


def generate_synthetic_bars_for_specs(
    symbol: str,
    timeframe: str,
    start_date: date = date(2024, 1, 1),
    num_days: int = 20,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Generate deterministic synthetic bar data for testing Mode A."""
    rng = np.random.default_rng(seed)
    bars: list[dict[str, Any]] = []

    step_sec = 60 if timeframe.upper() in ("1M", "M1") else (300 if timeframe.upper() in ("5M", "M5") else (900 if timeframe.upper() in ("15M", "M15") else (3600 if timeframe.upper() in ("1H", "H1") else 14400)))

    base_price = 2000.0 if symbol == "XAUUSD" else (1.0800 if symbol == "EURUSD" else (1.2600 if symbol == "GBPUSD" else 150.00))

    curr_dt = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=UTC)
    end_dt = curr_dt + timedelta(days=num_days)

    curr_p = base_price
    while curr_dt < end_dt:
        if curr_dt.weekday() < 5:
            ret = rng.normal(0.0001, 0.001)
            op = curr_p
            cp = op * (1.0 + ret)
            hp = max(op, cp) + abs(rng.normal(0, 0.0005))
            lp = min(op, cp) - abs(rng.normal(0, 0.0005))
            vol = float(rng.integers(100, 1000))
            bars.append({
                "timestamp": curr_dt,
                "open": round(op, 5),
                "high": round(hp, 5),
                "low": round(lp, 5),
                "close": round(cp, 5),
                "volume": vol,
            })
            curr_p = cp
        curr_dt += timedelta(seconds=step_sec)

    return bars


class R001Orchestrator:
    """R001 Program Orchestrator managing study execution across 14 eligible datasets."""

    def __init__(
        self,
        bootstrap_iterations: int = 2000,
        random_seed: int = 42,
        alpha_family_a: float = 0.01,
        q_star_family_b: float = 0.05,
    ) -> None:
        self.bootstrap_iterations = bootstrap_iterations
        self.random_seed = random_seed
        self.alpha_family_a = alpha_family_a
        self.q_star_family_b = q_star_family_b

    def compute_family_b(
        self,
        dataset_results: list[R001DatasetResult],
        blocks_map: dict[str, list[TradingDayBlock]],
    ) -> R001FamilyBResult:
        """Generate Family B secondary transition structure across 42 units.

        Pending human methodology governance approval of transition definitions,
        all 42 units are explicitly set to NOT_IMPLEMENTED_PENDING_METHOD_DECISION
        and processed through the fixed M=42 FDR adjustment infrastructure.
        """
        transitions_raw: list[FamilyBTransitionSummary] = []

        sorted_datasets = sorted(dataset_results, key=lambda ds: ds.dataset_ref.dataset_id)
        for ds in sorted_datasets:
            d_id = ds.dataset_ref.dataset_id
            blocks = blocks_map.get(d_id, [])
            valid_blocks = [b for b in blocks if b.has_all_sessions]
            n = len(valid_blocks)

            for trans_name in ("Asia->London", "London->NY", "NY->Asia"):
                transitions_raw.append(
                    FamilyBTransitionSummary(
                        dataset_id=d_id,
                        transition_name=trans_name,
                        sample_size_n=n,
                        statistic_value=0.0,
                        p_value_raw=1.0,
                        status=StatisticalResultStatus.NOT_IMPLEMENTED_PENDING_METHOD_DECISION,
                        metadata={
                            "pending_reason": (
                                "Family B transition definitions are not approved in frozen specification v3.1.0"
                            )
                        },
                    )
                )

        return adjust_family_b_bh(transitions_raw, q_star=self.q_star_family_b, expected_m=42)

    def compute_family_c_and_robustness(
        self,
        study_result: R001StudyResult,
        family_b: R001FamilyBResult,
    ) -> tuple[FamilyCResult, RobustnessMatrix]:
        """Compute Family C exploratory checks and 4D robustness evaluation matrix.

        Because empirical sensitivity and multi-horizon robustness methodologies
        are pending human scientific governance decisions, returns typed
        NOT_IMPLEMENTED_PENDING_METHOD_DECISION without fabricated metrics.
        """
        family_c = FamilyCResult(
            status=StatisticalResultStatus.NOT_IMPLEMENTED_PENDING_METHOD_DECISION,
            pber_horizons={},
            volatility_regimes={},
            sub_periods={},
            metadata={
                "pending_reason": (
                    "Family C multi-horizon PBER and volatility regime splits are not approved in frozen specification v3.1.0"
                )
            },
        )

        robustness = RobustnessMatrix(
            status=StatisticalResultStatus.NOT_IMPLEMENTED_PENDING_METHOD_DECISION,
            symbol_robustness={},
            timeframe_robustness={},
            subperiod_robustness={},
            volatility_robustness={},
            verdict="NOT_IMPLEMENTED_PENDING_METHOD_DECISION",
        )

        return family_c, robustness

    def run_mode_a_synthetic(self, num_days_per_dataset: int = 15) -> tuple[R001StudyResult, R001FamilyBResult, FamilyCResult, RobustnessMatrix]:
        """Execute R001 Orchestrator in Mode A (Controlled In-Memory Synthetic Fixtures)."""
        dataset_results: list[R001DatasetResult] = []
        blocks_map: dict[str, list[TradingDayBlock]] = {}

        for idx, spec in enumerate(FROZEN_R001_DATASET_SPECS):
            d_id = spec["dataset_id"]
            sym = spec["symbol"]
            tf = spec["timeframe"]

            bars = generate_synthetic_bars_for_specs(sym, tf, num_days=num_days_per_dataset, seed=self.random_seed + idx)

            ref = DatasetReference(
                dataset_id=d_id,
                symbol=sym,
                timeframe=tf,
                sha256="0" * 64,
                rows=len(bars),
                start_timestamp=bars[0]["timestamp"].isoformat(),
                end_timestamp=bars[-1]["timestamp"].isoformat(),
            )

            import pyarrow as pa

            ts_list = [b["timestamp"] for b in bars]
            ts_array = pa.array(ts_list, type=pa.timestamp("ns", tz="UTC"))
            pa_table = pa.Table.from_pydict({
                "timestamp": ts_array,
                "open": [b["open"] for b in bars],
                "high": [b["high"] for b in bars],
                "low": [b["low"] for b in bars],
                "close": [b["close"] for b in bars],
                "volume": [b["volume"] for b in bars],
            })

            blocks = SessionBuilder.build_blocks_from_table(pa_table, dataset_id=d_id, symbol=sym, timeframe=tf)
            blocks_map[d_id] = blocks

            runner = R001DatasetRunner(
                dataset_ref=ref,
                blocks=blocks,
                bootstrap_iterations=min(100, self.bootstrap_iterations),
                random_seed=self.random_seed,
                alpha=self.alpha_family_a,
            )
            ds_res = runner.execute()
            dataset_results.append(ds_res)

        aggregator = R001StudyAggregator(alpha=self.alpha_family_a, fixed_family_m=70)
        study_res = aggregator.aggregate(dataset_results)

        provenance = R001ProvenanceVerifier.capture_environment(
            execution_mode="MODE_A",
            dataset_ids=[s["dataset_id"] for s in FROZEN_R001_DATASET_SPECS],
            dataset_hashes={s["dataset_id"]: s["sha256"] for s in FROZEN_R001_DATASET_SPECS},
            dataset_paths={s["dataset_id"]: "in_memory_synthetic" for s in FROZEN_R001_DATASET_SPECS},
            symbols=sorted({s["symbol"] for s in FROZEN_R001_DATASET_SPECS}),
            timeframes=sorted({s["timeframe"] for s in FROZEN_R001_DATASET_SPECS}),
            allow_dirty_git=True,
        )
        study_res = study_res.model_copy(update={"provenance": provenance})

        family_b_res = self.compute_family_b(dataset_results, blocks_map)
        family_c_res, robustness_res = self.compute_family_c_and_robustness(study_res, family_b_res)

        return study_res, family_b_res, family_c_res, robustness_res

    def run_mode_b_empirical(
        self,
        registry_path: str | Path = "datasets/dataset_registry.yaml",
        datasets_base_dir: str | Path = "datasets",
        spec_path: str | Path = "docs/research/R001_MARKET_SESSION_STRUCTURE.md",
        allow_dirty_git: bool = False,
    ) -> tuple[R001StudyResult, R001FamilyBResult, FamilyCResult, RobustnessMatrix]:
        """Execute R001 Orchestrator in Mode B (Real Empirical Corpus).

        Strict Requirements:
          1. Clean Git working tree enforced dynamically (fail-closed unless allow_dirty_git explicitly allowed).
          2. Frozen R001 specification file existence and SHA-256 verification.
          3. Dataset registry file existence and SHA-256 verification.
          4. Resolution of all 14 frozen R001 datasets through registry.
          5. Exclusion of D1/1D datasets.
          6. Physical file existence and SHA-256 verification against registry identity.
          7. Immutable Parquet loading and schema/UTC/timestamp/order validation.
          8. Session blocking and H1-H5 hypothesis execution via R001DatasetRunner.
          9. Global Family A fixed M=70 Holm-Bonferroni FWER step-down.
          10. Family B fixed M=42 infrastructure with NOT_IMPLEMENTED_PENDING_METHOD_DECISION.
          11. Family C and Robustness with NOT_IMPLEMENTED_PENDING_METHOD_DECISION.
          12. Provenance attachment to study result.
          13. Zero fallback to Mode A or synthetic data.
        """
        reg_file = Path(registry_path)
        if not reg_file.is_file():
            raise R001Error(f"Dataset registry file missing at path: {reg_file}", context={"registry_path": str(reg_file)})

        # 1. Require clean Git state (fail-closed by default)
        R001ProvenanceVerifier.verify_git_clean(allow_dirty=allow_dirty_git)

        # 2. Verify frozen spec and registry hashes
        R001ProvenanceVerifier.verify_spec_file(spec_path)
        R001ProvenanceVerifier.verify_registry_file(reg_file)

        # 3. Load authoritative dataset registry
        import yaml
        with open(reg_file, encoding="utf-8") as f:
            reg_data = yaml.safe_load(f) or {}

        registry_datasets = reg_data.get("datasets", {})
        if not isinstance(registry_datasets, dict):
            raise R001DataValidationError("Dataset registry has invalid format: missing 'datasets' mapping.")

        if len(FROZEN_R001_DATASET_SPECS) != 14:
            raise R001DataValidationError("Frozen R001 matrix must contain exactly 14 approved dataset specs.")

        seen_ids: set[str] = set()
        resolved_refs: list[DatasetReference] = []
        dataset_results: list[R001DatasetResult] = []
        blocks_map: dict[str, list[TradingDayBlock]] = {}

        verified_ids: list[str] = []
        verified_hashes: dict[str, str] = {}
        verified_paths: dict[str, str] = {}
        symbols_found: list[str] = []
        timeframes_found: list[str] = []

        import pyarrow.parquet as pq
        contract = R001DataContract()

        for spec in FROZEN_R001_DATASET_SPECS:
            d_id = spec["dataset_id"]
            exp_sym = spec["symbol"]
            exp_tf = spec["timeframe"]

            if d_id in seen_ids:
                raise R001DataValidationError(f"Duplicate dataset identity detected in R001 matrix: {d_id}")
            seen_ids.add(d_id)

            if d_id not in registry_datasets:
                raise R001DataValidationError(f"Approved dataset {d_id} not found in registry: {reg_file}")

            rec = registry_datasets[d_id]
            rec_sym = str(rec.get("symbol", ""))
            rec_tf = str(rec.get("timeframe", ""))

            if rec_sym != exp_sym:
                raise R001DataValidationError(
                    f"Dataset {d_id} symbol mismatch: expected {exp_sym}, got {rec_sym}",
                    context={"dataset_id": d_id, "expected": exp_sym, "actual": rec_sym},
                )

            if rec_tf.upper() != exp_tf.upper():
                raise R001DataValidationError(
                    f"Dataset {d_id} timeframe mismatch: expected {exp_tf}, got {rec_tf}",
                    context={"dataset_id": d_id, "expected": exp_tf, "actual": rec_tf},
                )

            if rec_tf.upper() in ("1D", "D1"):
                raise R001DataValidationError(
                    f"Daily dataset {d_id} ({rec_tf}) is strictly excluded from R001 intraday scope."
                )

            parquet_rel_path = rec.get("parquet_path", "")
            if not parquet_rel_path:
                raise R001DataValidationError(f"Dataset {d_id} missing 'parquet_path' in registry record.")

            parquet_full_path = Path(datasets_base_dir) / parquet_rel_path
            if not parquet_full_path.is_file():
                raise R001DataValidationError(f"Dataset {d_id} parquet file missing on disk: {parquet_full_path}")

            expected_sha = str(rec.get("parquet_sha256", ""))
            if not expected_sha:
                raise R001DataValidationError(f"Dataset {d_id} missing 'parquet_sha256' in registry record.")

            R001ProvenanceVerifier.verify_dataset_file(parquet_full_path, expected_sha)

            verified_ids.append(d_id)
            verified_hashes[d_id] = expected_sha
            verified_paths[d_id] = str(parquet_full_path)
            symbols_found.append(rec_sym)
            timeframes_found.append(rec_tf)

            table = pq.read_table(parquet_full_path)
            contract.validate_table(table)

            blocks = SessionBuilder.build_blocks_from_table(table, dataset_id=d_id, symbol=rec_sym, timeframe=rec_tf)
            blocks_map[d_id] = blocks

            ts_col = table["timestamp"]
            start_ts = str(ts_col[0].as_py()) if table.num_rows > 0 else ""
            end_ts = str(ts_col[-1].as_py()) if table.num_rows > 0 else ""

            ref = DatasetReference(
                dataset_id=d_id,
                symbol=rec_sym,
                timeframe=rec_tf,
                sha256=expected_sha,
                rows=table.num_rows,
                start_timestamp=start_ts,
                end_timestamp=end_ts,
            )
            resolved_refs.append(ref)

            runner = R001DatasetRunner(
                dataset_ref=ref,
                blocks=blocks,
                bootstrap_iterations=self.bootstrap_iterations,
                random_seed=self.random_seed,
                alpha=self.alpha_family_a,
            )
            ds_res = runner.execute()
            dataset_results.append(ds_res)

        aggregator = R001StudyAggregator(alpha=self.alpha_family_a, fixed_family_m=70)
        study_res = aggregator.aggregate(dataset_results)

        provenance = R001ProvenanceVerifier.capture_environment(
            execution_mode="MODE_B",
            dataset_ids=verified_ids,
            dataset_hashes=verified_hashes,
            dataset_paths=verified_paths,
            symbols=sorted(set(symbols_found)),
            timeframes=sorted(set(timeframes_found)),
            registry_path=reg_file,
            spec_path=Path(spec_path),
            allow_dirty_git=allow_dirty_git,
        )
        study_res = study_res.model_copy(update={"provenance": provenance})

        family_b_res = self.compute_family_b(dataset_results, blocks_map)
        family_c_res, robustness_res = self.compute_family_c_and_robustness(study_res, family_b_res)

        return study_res, family_b_res, family_c_res, robustness_res
