# ATHENA R001 — EXECUTION ADAPTER IMPLEMENTATION PLAN

**Document Version**: `1.0.0`  
**Research Program**: R001 — Market Session Structure  
**Frozen Specification**: `docs/research/R001_MARKET_SESSION_STRUCTURE.md` (v3.1.0)  
**Readiness Audit**: `docs/research/R001_EXECUTION_READINESS_AUDIT.md` (v2.0.0)  
**Status**: **DESIGN ONLY — AWAITING HUMAN APPROVAL BEFORE IMPLEMENTATION**

---

## 1. Executive Summary

The ATHENA R001 scientific research specification is **frozen** and **approved**. The execution readiness audit concluded with a verdict of **YELLOW — EXECUTION POSSIBLE WITH EXPLICIT LIMITATIONS**. While ATHENA core (`src/athena/`) provides underlying data ingestion, cataloging, and validation capabilities, a dedicated, isolated **R001 Execution Adapter** (`src/athena/research/r001/`) is required to bind the frozen $H_1$–$H_5$ hypotheses, session boundary partitions, trading-day blocking models, non-parametric statistical tests, and $BC_a$ bootstrap confidence intervals to ATHENA's execution engine.

This document presents the complete architectural design and phased implementation plan for the R001 Execution Adapter. Following ATHENA governance rules:
- **No core source code** (`src/athena/core/`, `src/athena/datasets/`, etc.) will be modified.
- **No statistical methodology or hypothesis threshold** will be altered.
- **No live trading, synthetic production data, or uncontrolled randomness** will be introduced.
- **Implementation will NOT begin** until explicit human approval is received.

---

## 2. Current Architecture Inspection

A thorough inspection of ATHENA's codebase (`D:\Athena\src\athena`) established the exact existing call paths and interfaces:

1. **Research Execution Engine** (`src/athena/research/execution.py`):
   - `ResearchExecutionEngine` manages research job lifecycles through 5 stages (`VALIDATING`, `GENERATING`, `RUNNING`, `ANALYZING`, `COMPLETE`).
   - Primarily designed for strategy parameter sweeps and simulation runs across `Simulator` and `FeaturePipeline`.
   - Leverages `DatasetService` for Parquet table loading and registers runs into `ExperimentRegistry` and `ExperimentCatalog`.

2. **Dataset Infrastructure** (`src/athena/datasets/`):
   - `DatasetService` (`service.py`) acts as master facade for dataset loading, fingerprinting, storage, and catalog registration.
   - `FingerprintEngine` (`fingerprint.py`) computes 64KB chunk cryptographic SHA-256 digests and sequential dataset IDs (`DS_XXXXXX`).
   - `DatasetRegistryV3` (`registry.py`) maintains `dataset_registry.json` tracking physical file locations, SHA-256 digests, row counts, and UTC timestamp ranges.

3. **Catalog & Provenance** (`src/athena/catalog/`):
   - `ExperimentRecord` (`models.py`) records immutable experiment metadata (`experiment_id`, `timestamp_utc`, `symbol`, `timeframe`, `strategy_name`, `dataset_sha256`, `metrics`, `artifact_paths`).
   - `ExperimentCatalog` (`catalog.py`) handles duplicate detection, ranking, and reproducibility verification.

4. **Knowledge Engine** (`src/athena/knowledge/`):
   - `KnowledgeEngine` (`engine.py`) ingests `ExperimentRecord` objects, aggregates Bayesian evidence, detects contradictions, scores confidence, and builds `ResearchKnowledgeGraph`.

5. **Campaign Infrastructure** (`src/athena/campaign/`):
   - `CampaignEngine` (`engine.py`) orchestrates multi-hypothesis campaigns, tracking conviction via `BayesianEvidenceAccumulator` and logging state to `CampaignLedger`.

---

## 3. SciPy Capability Verification (Empirical Evidence)

Executed directly against host virtual environment (`D:\Athena\.venv312\Scripts\python.exe`, Python 3.12.13, SciPy 1.18.1):

| Function / Test | Availability | Signature / Evidence | Classification & Required Action |
| :--- | :--- | :--- | :--- |
| `friedmanchisquare` | **Available** | `(*samples, axis=0, nan_policy='propagate', keepdims=False)` | **A. Directly available in `scipy.stats`** |
| `wilcoxon` | **Available** | `(x, y=None, zero_method='wilcox', correction=False, alternative='two-sided', method='auto', axis=0, nan_policy='propagate', keepdims=False)` | **A. Directly available in `scipy.stats`** |
| `mannwhitneyu` | **Available** | `(x, y, use_continuity=True, alternative='two-sided', axis=0, method='auto', nan_policy='propagate', keepdims=False)` | **A. Directly available in `scipy.stats`** |
| **Cochran's Q** | **MISSING** | `AttributeError: module 'scipy.stats' has no attribute 'cochrans_q'` | **D. Missing in environment & ATHENA core; requires dedicated implementation in R001 adapter** |
| **McNemar Test** | **MISSING** | `AttributeError: module 'scipy.stats' has no attribute 'mcnemar'` | **D. Missing in environment & ATHENA core; requires dedicated implementation in R001 adapter** |

*Note*: `statsmodels` is **not installed** in the virtual environment. Cochran's Q and McNemar tests will be implemented purely from mathematical specifications within `src/athena/research/r001/stats.py` using `numpy` and `scipy.stats.chi2` / `scipy.stats.binom`.

---

## 4. Bootstrap Capability Verification (Empirical Evidence)

Inspection of `src/athena/validation/monte_carlo.py` and ATHENA validation engine established:

| Required R001 Bootstrap Property | Core Status | Architectural Gap & Adapter Requirement |
| :--- | :--- | :--- |
| **A. Block resampling capability** | **Available** | `MonteCarloResampler.stationary_bootstrap` implements Politis & Romano (1994) geometric block lengths over 1D series. |
| **B. Trading-day block resampling** | **MISSING** | Core operates on 1D return vectors or row indices. R001 requires resampling whole `TradingDayBlock` $D_i$ units containing linked Asian, London, and NY sessions. |
| **C. 2,000 iterations** | **Available** | Supported via `iterations=2000` parameter. |
| **D. $BC_a$ confidence intervals** | **MISSING** | Core computes basic percentile CIs (`np.percentile`). R001 specifies Bias-Corrected and Accelerated ($BC_a$) CIs with jackknife acceleration $a$ and bias $z_0$. |
| **E. Deterministic seed support** | **Available** | Supported via `np.random.default_rng(random_seed=42)`. |
| **F. CI output format** | **Available** | Returns `tuple[float, float]` (lower, upper). |

*Adapter Requirement*: Implement a dedicated `TradingDayBlockBootstrap` engine in `src/athena/research/r001/bootstrap.py` implementing $D_i$ day resampling and $BC_a$ interval estimation.

---

## 5. R001 Adapter Architecture

To prevent contaminating ATHENA core, all R001 execution logic will reside strictly inside a dedicated namespace:

`src/athena/research/r001/`

```
src/athena/research/r001/
├── __init__.py                # Package exports
├── models.py                  # Pydantic data models for sessions, blocks, & results
├── data_contract.py           # Dataset verification, SHA check, & Parquet loader
├── session_builder.py         # UTC timestamp partitioning & TradingDay block builder
├── stats.py                   # Cochran's Q, McNemar, Kendall's W, Holm-Bonferroni, FDR
├── bootstrap.py               # Trading-day block resampling & BCa confidence intervals
├── hypotheses.py              # H1, H2, H3, H4, H5 statistical evaluation engines
├── runner.py                  # Master R001 execution orchestrator across 14 datasets
└── reporting.py               # JSON result serializer & Markdown report generator
```

### Module Responsibilities & Public Interfaces

1. `data_contract.py`:
   - Interface: `R001DataContract.load_and_verify(dataset_id: str, expected_sha256: str) -> pa.Table`
   - Validates dataset identity, fingerprint match, row count, and UTC schema. Fails closed on mismatch.

2. `session_builder.py`:
   - Interface: `SessionBuilder.build_trading_day_blocks(table: pa.Table) -> list[TradingDayBlock]`
   - Partitions M1 bars into Asian, London, and New York windows. Assembles complete `TradingDayBlock` structures.

3. `stats.py`:
   - Interfaces:
     - `cochrans_q_test(outcomes: np.ndarray) -> TestResult`
     - `mcnemar_test(contingency_table: np.ndarray, exact: bool = True) -> TestResult`
     - `holm_bonferroni_adjust(p_values: list[float], alpha: float = 0.01) -> list[AdjustedPValue]`
     - `benjamini_hochberg_adjust(p_values: list[float], q: float = 0.05) -> list[AdjustedPValue]`
     - `kendalls_w(ranks: np.ndarray) -> float`

4. `bootstrap.py`:
   - Interface: `TradingDayBootstrap.compute_bca_ci(blocks: list[TradingDayBlock], statistic_fn: Callable, iterations: int = 2000, seed: int = 42) -> tuple[float, float]`

5. `hypotheses.py`:
   - Interface: `H1Engine.evaluate(blocks: list[TradingDayBlock]) -> H1Result` (similarly for `H2Engine`–`H5Engine`).

6. `runner.py`:
   - Interface: `R001Runner.execute_program() -> R001ProgramResult`
   - Executes $H_1$–$H_5$ across all 14 datasets, applies FWER/FDR controls, generates provenance records.

---

## 6. Dataset Input Contract

The adapter consumes datasets strictly through `DatasetService` and `DatasetRegistryV3`. It will **never** download data, generate synthetic data, or alter raw files.

### Verification Contract
Before processing any dataset, `R001DataContract` executes:

1. Lookup `dataset_id` in `DatasetRegistryV3`.
2. Verify `symbol`, `timeframe`, and `asset_class` match the approved R001 dataset matrix.
3. Compute SHA-256 digest of the physical Parquet file using `FingerprintEngine.compute_sha256()`.
4. Assert computed SHA-256 matches `expected_sha256` recorded in `R001_MARKET_SESSION_STRUCTURE.md`.
5. Verify column schema (`timestamp` as UTC, `open`, `high`, `low`, `close`, `volume`).

### Fail-Closed Trigger
If any check fails (missing dataset, SHA-256 mismatch, wrong timeframe, non-UTC timestamp), execution **immediately aborts** with `R001DataValidationError`. No zero substitution or fallback dataset is permitted.

---

## 7. Session Builder Design

Deterministic UTC bar partitioning rule per frozen specification:

- **Asian Session**: `00:00:00 <= timestamp < 08:00:00 UTC`
- **London Session**: `08:00:00 <= timestamp < 16:00:00 UTC`
- **New York Session**: `16:00:00 <= timestamp < 24:00:00 UTC`

### Strict Boundary Rules
- Timestamp `08:00:00.000` belongs strictly to **London**, NOT Asian.
- Timestamp `16:00:00.000` belongs strictly to **New York**, NOT London.
- Timestamp `00:00:00.000` belongs strictly to the **Asian** session of the new date.
- **No timezone inference**: Inputs are required to be ISO-8601 UTC.
- **No Daylight Saving Time adjustments**: Fixed 8-hour UTC windows.

---

## 8. Trading-Day Block Model

Representation of daily session dependence:

```python
class SessionWindow(BaseModel):
    session_type: str  # 'Asian', 'London', 'New York'
    start_time: datetime
    end_time: datetime
    bars_count: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    realized_volatility: float
    sder: float

class TradingDayBlock(BaseModel):
    trading_date: date
    asian: SessionWindow | None
    london: SessionWindow | None
    new_york: SessionWindow | None

    @property
    def is_complete(self) -> bool:
        return (
            self.asian is not None and self.asian.bars_count >= 400 and
            self.london is not None and self.london.bars_count >= 400 and
            self.new_york is not None and self.new_york.bars_count >= 400
        )
```

### Missing Observation & Weekend Protocol
- **Complete Day**: Contains all 3 sessions with $\ge 400$ M1 bars each (nominal 480 bars).
- **Incomplete / Partial Day**: Missing one or more sessions, or bar count $< 400$. Excluded from repeated-measures analysis.
- **Weekends**: Saturday/Sunday bars automatically filtered out.
- **Missing Data Handling**: **Zero substitution is strictly forbidden**. Days with missing sessions are omitted from paired/repeated-measures tests to maintain scientific validity.

---

## 9. H1 Design — Intraday Session Volatility

- **Objective**: Test whether session realized volatility differs significantly across Asian, London, and NY.
- **Metric**: Session Realized Volatility $RV_{s,i} = \sqrt{\sum_{t=1}^{N} r_{t}^2}$ where $r_t = \ln(C_t / C_{t-1})$.
- **Primary Test**: Friedman Repeated-Measures Test across matched $(RV_{\text{Asian},i}, RV_{\text{London},i}, RV_{\text{NY},i})$ triples.
- **Post-Hoc**: Pairwise Wilcoxon Signed-Rank tests (Asian vs London, London vs NY, Asian vs NY).
- **FWER Control**: Holm-Bonferroni correction at $\alpha = 0.01$.
- **Effect Size**: Kendall's $W$ for Friedman test; Rank-Biserial correlation $r_{\text{rb}}$ for Wilcoxon pairs.

---

## 10. H2 Design — Session Directional Efficiency Ratio (SDER)

- **Objective**: Test whether session directional efficiency differs significantly across sessions.
- **Metric**: $SDER_{s,i} = \frac{|C_{s,\text{end}} - O_{s,\text{start}}|}{\sum_{t=1}^{N} |C_t - C_{t-1}|} \in [0, 1]$.
- **Primary Test**: Friedman Repeated-Measures Test across matched $(SDER_{\text{Asian},i}, SDER_{\text{London},i}, SDER_{\text{NY},i})$ triples.
- **Post-Hoc**: Pairwise Wilcoxon Signed-Rank tests with Holm-Bonferroni correction ($\alpha = 0.01$).
- **Effect Size**: Kendall's $W$ and pairwise rank-biserial correlation $r_{\text{rb}}$.

---

## 11. H3 Design — Intraday Session Reversals

- **Objective**: Test whether intraday session reversal events occur with equal frequency across session pairs.
- **Reversal Definition**: Binary indicator $Rev_{s,i} = 1$ if session direction opposes preceding session direction ($\text{Sign}(\Delta P_{s,i}) \neq \text{Sign}(\Delta P_{s-1,i})$) AND magnitude exceeds $1.0 \times ATR_{14}$.
- **Primary Test**: Cochran's Q Test on matched daily binary outcomes $(Rev_{\text{Asian},i}, Rev_{\text{London},i}, Rev_{\text{NY},i})$.
- **Post-Hoc**: Pairwise McNemar tests on matched binary pairs (Exact binomial p-values for $b+c < 25$, continuity-corrected $\chi^2$ for $b+c \ge 25$).
- **FWER Control**: Holm-Bonferroni correction at $\alpha = 0.01$.
- **Effect Size**: Odds Ratio $OR = b / c$ and Cohen's $g = |b/(b+c) - 0.5|$.

---

## 12. H4 Design — Session Range Breakouts

- **Objective**: Test whether breakout frequency differs across sessions.
- **Breakout Definition**: Binary outcome $BO_{s,i} = 1$ if session high/low exceeds the prior session's high/low.
- **Primary Test**: Cochran's Q Test across matched daily binary outcomes.
- **Post-Hoc**: Pairwise McNemar tests with Holm-Bonferroni correction ($\alpha = 0.01$).
- **Effect Size**: Odds Ratio $OR$ and Cohen's $g$.
- **Distinction from H5**: H4 measures **breakout occurrence frequency**, whereas H5 evaluates **ex-post performance conditional on breakout**.

---

## 13. H5 Design — Post-Breakout Efficiency (PBER)

- **Asian Range Construction**: Fixed window `00:00 <= t < 08:00 UTC`. Range completes at `08:00 UTC`.
- **Eligible Breakout Sessions**: London (`08:00–16:00 UTC`) and New York (`16:00–24:00 UTC`). No bar inside Asian window may trigger an Asian range breakout.
- **Primary Breakout Event**: First bar in London/NY where $C_t > High_{\text{Asian}}$ or $C_t < Low_{\text{Asian}}$. Exactly 1 primary breakout per session/day.
- **Horizon**: 2-hour post-breakout window ($H = 120$ M1 bars).
- **Ex-Post Metrics**:
  - Maximum Favorable Excursion: $MFE = \max(P_t - P_{\text{entry}})$ (long) or $\max(P_{\text{entry}} - P_t)$ (short).
  - Maximum Adverse Excursion: $MAE = \max(P_{\text{entry}} - P_t)$ (long) or $\max(P_t - P_{\text{entry}})$ (short).
  - Post-Breakout Efficiency Ratio: $PBER = \frac{MFE}{MFE + MAE} \in [0, 1]$.
- **Primary Paired Analysis**: Paired Wilcoxon Signed-Rank test between London $PBER(D_i)$ and New York $PBER(D_i)$ on days where BOTH sessions experience Asian range breakouts.
- **Secondary Unpaired Analysis**: Mann-Whitney U test across all London breakouts vs all NY breakouts (reported as secondary).

---

## 14. Multiple Testing Architecture

R001 separates hypothesis tests into strict testing families to prevent exploratory findings from inflating family-wise error rates:

```
R001 Testing Architecture
├── Family A: Confirmatory Primary Hypotheses (H1, H2, H3, H4, H5 primary tests)
│   └── Holm-Bonferroni FWER Control (Alpha = 0.01)
├── Family B: Post-Hoc Pairwise Tests (Pairwise Wilcoxon & McNemar tests)
│   └── Holm-Bonferroni FWER Control (Alpha = 0.01)
└── Family C: Exploratory & Subgroup Analyses (Unpaired H5, secondary assets)
    └── Benjamini-Hochberg FDR Control (q = 0.05)
```

No result from Family C will be reported as confirmatory.

---

## 15. Bootstrap Architecture

- **Resampling Unit**: `TradingDayBlock` $D_i$ (preserves intra-day session dependency structure).
- **Iterations**: 2,000 bootstrap iterations per metric/test.
- **Random Seed**: `random_seed = 42` via `np.random.default_rng(42)`.
- **Confidence Intervals**: 95% $BC_a$ (Bias-Corrected and Accelerated) CIs:
  $$\hat{z}_0 = \Phi^{-1}\left( \frac{\#\{\hat{\theta}^*_b < \hat{\theta}\}}{B} \right)$$
  $$a = \frac{\sum_{i=1}^n (\bar{\theta}_{(\cdot)} - \hat{\theta}_{(i)})^3}{6 \left[ \sum_{i=1}^n (\bar{\theta}_{(\cdot)} - \hat{\theta}_{(i)})^2 \right]^{3/2}}$$
  where $\hat{\theta}_{(i)}$ are jackknife estimates deleting trading day $D_i$.

---

## 16. Provenance & Metadata Schema

Every generated result produces an immutable provenance record adhering to `ExperimentRecord` standards:

```python
class R001ResultRecord(BaseModel):
    experiment_id: str
    program_id: str = "R001"
    hypothesis_id: str  # 'H1', 'H2', 'H3', 'H4', 'H5'
    dataset_id: str
    symbol: str
    timeframe: str
    dataset_sha256: str
    execution_timestamp_utc: str
    sample_size_days: int
    missing_days_count: int
    test_statistic_name: str
    test_statistic_value: float
    raw_p_value: float
    adjusted_p_value: float
    testing_family: str  # 'Family_A', 'Family_B', 'Family_C'
    effect_size_name: str
    effect_size_value: float
    bca_ci_95: tuple[float, float]
    bootstrap_iterations: int = 2000
    random_seed: int = 42
    is_statistically_significant: bool
    git_commit_hash: str
```

---

## 17. Failure Model (Fail-Closed Governance)

Execution strictly aborts with a structured `R001ExecutionError` if any of the following occur:

1. **Dataset Error**: Missing Parquet file, SHA-256 digest mismatch, or unreadable schema.
2. **Sample Size Error**: Valid `TradingDayBlock` count $N < 30$ days for an asset.
3. **Session Partition Error**: Non-UTC timestamps or missing price columns.
4. **Statistical Error**: Zero variance in metric vector (prevents division by zero in test statistics).
5. **Bootstrap Error**: Non-convergence or infinite values in $BC_a$ jackknife calculations.
6. **Artifact Error**: Directory read/write permission failures.

**Zero Tolerance**: No exceptions swallowed silently, no metrics fabricated, no fallback datasets substituted.

---

## 18. Host Resource & Performance Design

- **Hardware Profile**: 2 CPU cores / 4 logical threads, 8 GB RAM.
- **Processing Strategy**: Sequential dataset iteration (1 dataset at a time in memory).
- **Memory Ceiling**: $< 1.5$ GB peak RAM usage.
- **Estimated Runtime**: $\approx 2.8$ minutes across all 14 intraday Parquet datasets.
- **Concurrency Recommendation**: Single-process sequential execution (`workers=1`) for mathematical determinism and memory safety.

---

## 19. Comprehensive Test Plan

Unit test suite in `tests/research/`:

1. `test_r001_session_builder.py`:
   - Boundary tests for `08:00:00.000` (London start) and `16:00:00.000` (NY start).
   - Weekend bar exclusion and incomplete day filtering.
2. `test_r001_stats.py`:
   - Cochran's Q test implementation against verified textbook numerical examples.
   - McNemar test implementation with exact binomial and $\chi^2$ continuity correction.
   - Holm-Bonferroni and Benjamini-Hochberg adjustment correctness.
   - Kendall's $W$ calculation verification.
3. `test_r001_hypotheses.py`:
   - Verification of $H_1$, $H_2$, $H_3$, $H_4$, $H_5$ calculation engines using synthetic deterministic fixtures.
   - Ex-post PBER calculation and Asian range completion enforcement at 08:00 UTC.
4. `test_r001_bootstrap.py`:
   - Trading-day block preservation during resampling.
   - $BC_a$ CI estimation accuracy against known distributions.
   - Seed determinism (`random_seed=42`).
5. `test_r001_runner.py`:
   - Data contract verification and SHA-256 failure path tests.
   - Fail-closed error handling verification.

---

## 20. Reporting & Artifact Outputs

Upon execution completion, the adapter writes:

1. **Machine-Readable**: `artifacts/research/R001/results.json` containing serialized `R001ResultRecord` items.
2. **Human-Readable**: `docs/research/R001_RESEARCH_REPORT.md` formatted with scientific summaries:
   - Executive Findings table.
   - Hypothesis-by-hypothesis breakdown ($H_1$–$H_5$).
   - Statistical test tables (Test Statistic, Raw P-value, Adjusted P-value, Effect Size, 95% $BC_a$ CI).
   - Provenance and reproducibility verification matrix.

---

## 21. Knowledge Graph Handoff Design

To prevent polluting the Knowledge Graph with unvalidated findings:

1. R001 outputs standard `R001ResultRecord` items.
2. An automated converter transforms completed R001 result records into canonical `ExperimentRecord` objects.
3. Records are registered in `ExperimentCatalog`.
4. Only upon explicit human review and validation approval will `KnowledgeEngine.build()` be executed to incorporate R001 findings into `graph.json`.

---

## 22. Campaign Integration Recommendation

- **Recommendation**: **Option A — Direct Research Program Execution via `R001Runner`**.
- **Rationale**: R001 evaluates market microstructure across historical datasets without searching over strategy parameter spaces. Running through `CampaignEngine` would require wrapping non-parametric hypothesis tests into synthetic strategy objects, adding unnecessary complexity. Direct execution through `R001Runner` keeps the architecture clean, transparent, and direct.

---

## 23. File Plan

### New Files to Add (`src/athena/research/r001/` & `tests/research/`)
1. `src/athena/research/r001/__init__.py` — Package exports.
2. `src/athena/research/r001/models.py` — Pydantic models for sessions, blocks, & results.
3. `src/athena/research/r001/data_contract.py` — Dataset verification & Parquet loader.
4. `src/athena/research/r001/session_builder.py` — UTC session partitioning & block builder.
5. `src/athena/research/r001/stats.py` — Cochran's Q, McNemar, Kendall's W, Holm-Bonferroni, FDR.
6. `src/athena/research/r001/bootstrap.py` — Trading-day block bootstrap & $BC_a$ CIs.
7. `src/athena/research/r001/hypotheses.py` — $H_1$–$H_5$ statistical calculation engines.
8. `src/athena/research/r001/runner.py` — Master R001 execution orchestrator.
9. `src/athena/research/r001/reporting.py` — JSON/Markdown report generator.
10. `tests/research/test_r001_session_builder.py` — Session builder unit tests.
11. `tests/research/test_r001_stats.py` — Statistical tests unit tests.
12. `tests/research/test_r001_hypotheses.py` — $H_1$–$H_5$ engines unit tests.
13. `tests/research/test_r001_bootstrap.py` — Bootstrap unit tests.
14. `tests/research/test_r001_runner.py` — Runner and integration unit tests.

### Files to Modify
- **NONE**. No existing files in `src/athena/` core or `tests/` will be modified.

### Files to Delete
- **NONE**.

---

## 24. Architectural Invariants Preserved

1. **Core Isolation**: ATHENA core remains completely untouched.
2. **PyProject Integrity**: Dependencies in `pyproject.toml` remain unmodified.
3. **Strict Typing**: All new code written with strict type annotations (`mypy --strict` compliant).
4. **Zero Live Trading**: R001 is strictly historical descriptive research.
5. **No Look-Ahead Bias**: Session windows, Asian range completion (08:00 UTC), and post-breakout horizons are enforced strictly chronologically.
6. **Reproducibility**: Deterministic seed (`42`) and cryptographic SHA-256 fingerprinting.

---

## 25. Phased Implementation Plan

```
Phase 1: Foundation & Data Models (models.py, data_contract.py)
   ↓
Phase 2: Session Partitioning & Trading-Day Builder (session_builder.py)
   ↓
Phase 3: Statistical Test Engines (stats.py — Cochran's Q, McNemar, Holm-Bonferroni)
   ↓
Phase 4: Trading-Day Block Bootstrap Engine (bootstrap.py — BCa CIs)
   ↓
Phase 5: Hypothesis Engines H1 & H2 (hypotheses.py)
   ↓
Phase 6: Hypothesis Engines H3, H4, & H5 (hypotheses.py)
   ↓
Phase 7: Program Runner & Reporting (runner.py, reporting.py)
   ↓
Phase 8: Comprehensive Unit Test Suite (tests/research/test_r001_*.py)
   ↓
Phase 9: Full R001 Execution Dry-Run & Report Generation
```

### Phase Details & Acceptance Criteria

- **Phase 1: Foundation & Data Models**
  - Files: `src/athena/research/r001/models.py`, `src/athena/research/r001/data_contract.py`
  - Acceptance Criteria: SHA-256 verification and Parquet loading pass for all 14 datasets.

- **Phase 2: Session Builder**
  - Files: `src/athena/research/r001/session_builder.py`
  - Acceptance Criteria: Exact UTC session boundary partitioning verified by unit tests; incomplete days correctly flagged.

- **Phase 3: Statistical Utilities**
  - Files: `src/athena/research/r001/stats.py`
  - Acceptance Criteria: Cochran's Q and McNemar test outputs verified against numerical benchmark datasets.

- **Phase 4: Bootstrap Engine**
  - Files: `src/athena/research/r001/bootstrap.py`
  - Acceptance Criteria: $BC_a$ confidence intervals match expected statistical bounds; deterministic seed output confirmed.

- **Phase 5 & 6: Hypothesis Engines ($H_1$–$H_5$)**
  - Files: `src/athena/research/r001/hypotheses.py`
  - Acceptance Criteria: All metrics computed correctly without look-ahead bias or NaN handling failures.

- **Phase 7 & 8: Runner, Reporting & Test Suite**
  - Files: `src/athena/research/r001/runner.py`, `src/athena/research/r001/reporting.py`, `tests/research/test_r001_*.py`
  - Acceptance Criteria: `pytest` passes with 100% success; `mypy src --strict` and `ruff check .` clean with 0 errors.

- **Phase 9: Full Dry-Run Execution**
  - Objective: Execute `R001Runner.execute_program()` across the 14 intraday Parquet datasets.
  - Acceptance Criteria: `results.json` and `R001_RESEARCH_REPORT.md` written cleanly to disk.

---

## 26. Risks & Mitigation Strategies

| Risk | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **Missing Statistical Primitives** | Medium | Cochran's Q and McNemar tests implemented directly in `stats.py` with rigorous unit test coverage against textbook samples. |
| **Non-UTC Timestamp Inputs** | High | Fail-closed validation in `data_contract.py` verifying timezone is UTC before session partitioning. |
| **Memory Exhaustion on 8GB Host** | Medium | Datasets loaded and processed sequentially (`workers=1`); memory cleared between datasets. |
| **Look-Ahead Bias in H5 Asian Range** | High | Strict Asian range freeze at `08:00 UTC`; London/NY breakouts evaluated purely on subsequent bars. |

---

## 27. Definition of Done

The R001 Execution Adapter implementation will be complete when:

1. All 9 proposed files in `src/athena/research/r001/` and 5 test files in `tests/research/` are created and fully typed.
2. `pytest` passes with 0 failures.
3. `mypy src --strict` passes with 0 errors across all 195+ source files.
4. `ruff check .` passes with 0 linting errors.
5. Full dry-run execution completes generating `results.json` and `R001_RESEARCH_REPORT.md`.
6. Git working tree clean, documented, staged, and committed per governance rules.

---

## 28. Final Recommendation

Proceed with the creation of the R001 Execution Adapter strictly adhering to the 9-phase implementation plan outlined in this document upon receiving explicit human approval.
