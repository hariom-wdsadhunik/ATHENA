# ATHENA v2 — Engineering Decision Log

This log tracks lightweight engineering design choices, refactoring decisions, and implementation conventions made during the development of ATHENA v2 that do not require full Architecture Decision Records (ADRs).

### [2026-09-23] DL-0045: Strategy S001 Failure-Mechanism Analysis (Descriptive Forensic Closure)

- **Context**: Following completion and acceptance of Strategy S001 baseline backtest B0 and cross-asset validation B1, the operator authorized a descriptive forensic analysis to investigate why the observed empirical results were negative. The task required evaluating only existing, frozen artifacts without running new backtests, modifying strategy logic, or conducting parameter searches.
- **Decision**:
  - **Why was the decision made?**: To rigorously decompose the empirical sources of negative expectancy across the 1,159 executed trades from B0 and B1, separating observed empirical facts from plausible interpretations and unestablished claims.
  - **What alternatives were considered?**: (a) Optimizing strategy parameters (e.g. stop distances, target multipliers) to find profitable configurations (strictly rejected by research governance); (b) Discarding underperforming assets or market regimes (strictly rejected as data snooping / survivorship bias); (c) Restricting analysis to narrative summary without generating reproducible structured data (rejected; comprehensive artifact generation was mandated).
  - **What are the trade-offs?**: Preserved strict freezing of S001 while producing 9 machine-readable analytical JSON artifacts in `artifacts/s001_failure_analysis/` and a comprehensive research tearsheet `docs/research/S001_FAILURE_MECHANISM_ANALYSIS.md`. Proved that negative expectancy is driven by realized payoff compression (1.28–1.32 vs 2.00 nominal), a persistent ~10%–13% win-rate deficit relative to the break-even threshold, and ~0.18–0.19 R per trade transaction drag, with uniform negative consistency across all 10 evaluated calendar years.
- **Approval Status**: Executed under explicit human operator authorization; analysis complete, S001 remains frozen.

---

### [2026-09-23] DL-0044: Strategy S001 B1 Cross-Asset Empirical Validation Execution

- **Context**: Strategy S001 (*H4 Liquidity Sweep + M5 Engulfing*) completed baseline empirical backtest B0 on XAUUSD, followed by a post-execution forensic governance audit (verdict `B0 ACCEPTED WITH DOCUMENTATION CORRECTION`). Under explicit operator authorization, Phase B1 was executed as a pre-registered cross-asset empirical validation across ATHENA's four canonical assets (`XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`) over the common test window (`2024-01-02` to `2026-07-15`), partitioned into In-Sample (IS: `2024-01-02` to `2025-06-30`) and Out-of-Sample (OOS: `2025-07-01` to endpoint).
- **Decision**:
  - **Why was the decision made?**: To validate whether the frozen, unoptimized S001 strategy mechanism exhibits generalizable positive risk-adjusted returns across multiple asset classes under institutional drag models, or whether the negative expectancy observed in B0 is structural across the canonical corpus.
  - **What alternatives were considered?**: (a) Optimizing parameters or filtering rules post-B0 prior to cross-asset testing (rejected as p-hacking / data snooping); (b) Testing on synthetic or proxy data (rejected by strict ATHENA zero-synthetic data governance); (c) Running B1 on an unpartitioned sample (rejected; pre-registered IS/OOS temporal split was mandated).
  - **What are the trade-offs?**: Evaluating a strictly unoptimized baseline across an 18-month IS and 10–12 month OOS window yielded trade counts below the 100-trade requirement for some partitions (XAUUSD IS=97, USDJPY IS=82, and all OOS partitions < 100). However, preserving strict experimental freezing provided uncompromised empirical evidence showing that S001 produced negative sample expectancy across all tested asset partitions under the frozen specification (IS Sharpe ranging from -0.10 to -3.07, DSR < 0.95), with zero parameter contamination.
- **Approval Status**: Executed under explicit human operator authorization; B1 completed and empirically closed.

---

### [2026-09-21] DL-0043: Institutional MetaTrader 5 Historical Export Acquisition & 24-Cell Corpus Completion (ENG-35)

- **Context**: The canonical Target Quantitative Research Corpus Matrix defines 24 combinations (4 instruments $\times$ 6 timeframes). In v1.0.0, 18 combinations were registered as available while 6 combinations (`EURUSD` 15m/1h/4h, `GBPUSD` 1m, `USDJPY` 1m/5m) were unpopulated (`status: UNAVAILABLE`, `reason: SOURCE_EXPORT_MISSING`) under technical debt item `ENG-35`. ATHENA scientific governance strictly forbids synthetic data, proxy substitutions, or third-party web scraping. Following human operator authorization to access the locally installed institutional MetaTrader 5 terminal (`terminal64.exe` Build 6182, broker feed MaziMatic Financial Services), authentic historical bar exports were acquired to complete the 24-cell matrix.
- **Decision**:
  - **Authentic Native MT5 Export**: Acquired genuine historical bars via the Python `MetaTrader5` API directly from the local MT5 terminal. Aligned query windows to preserve standard EET server time (UTC+2 / UTC+3), matching the exact timestamping conventions of existing datasets (`2024-01-02 00:00:00` start, ending `2026-05-11` or `2026-03-27`).
  - **Pre-Ingestion Quality Audit**: Validated all 6 staged export CSVs prior to catalog entry: verified strictly positive byte counts, canonical tab-delimited headers, strictly monotonic timestamps, zero duplicate timestamps, zero OHLC relationship violations ($\text{Low} \le \min(\text{Open}, \text{Close}) \le \max(\text{Open}, \text{Close}) \le \text{High}$), and zero negative volumes.
  - **Canonical Pipeline Ingestion**: Ingested all 6 files sequentially through `DatasetService.import_dataset()`:
    - `DS_000019`: `EURUSD` 15m (58,093 rows, health 97.87/100, SHA-256 `6c89e2d07a72a885b1174f5bb8c1e3d5a29e9a0baecf2b1ce0ff8d887b089a5d`)
    - `DS_000020`: `EURUSD` 1h (14,536 rows, health 99.63/100, SHA-256 `3504f54768b1606f3a5badb0e27a41a26bce8a53ba5aca09bbcd7aa27721ec3f`)
    - `DS_000021`: `EURUSD` 4h (3,764 rows, health 99.86/100, SHA-256 `9cf739ba13bc1b416d8ebe8d634c49884c0e401150128d38de84378b0ede4e4d`)
    - `DS_000022`: `GBPUSD` 1m (821,859 rows, health 97.53/100, SHA-256 `591bdba6d04313d2acaf0cd889fa510460914f7a0fc1936e4c60b4a02b43c1c6`)
    - `DS_000023`: `USDJPY` 1m (864,192 rows, health 97.77/100, SHA-256 `c31e85b65e938ceafac2c9125e37263b935258dfabe5cf2009fbb7d759b43d95`)
    - `DS_000024`: `USDJPY` 5m (173,787 rows, health 97.94/100, SHA-256 `aa9276cf13858b949e2c3eca49a6ab652c156dea26b2a022e60110d5081ae94c`)
    Generated immutable raw files in `datasets/raw/`, compressed ZSTD Parquet tables in `datasets/parquet/`, metadata JSONs in `datasets/metadata/`, validation scores in `datasets/validation/`, and incremented `counter.json` atomically to 24.
  - **100% Immutable Preservation of Existing Corpus & Research**: Verified cryptographic SHA-256 checksums of all 18 existing raw CSVs and 18 existing Parquet tables (`DS_000001` through `DS_000018`), confirming bit-for-bit identity. Preserved absolute immutability of historical research packages `src/athena/research/r001/` and `src/athena/research/r002/`.
  - **Authoritative Corpus Manifest**: Updated `CorpusManifest` (`version: 3.0`) in `datasets/registry/registry.json`: `total_intended: 24`, `available_count: 24` (100%), `unavailable_count: 0` (0%), `research_eligible_count: 24` (100%).
- **Approval Status**: Executed under explicit human operator authorization; closed technical debt item ENG-35.

---

### [2026-09-20] DL-0040: Remote API Ingress Rate Limiting & Zero Trust Dual-Zone Architecture (ENG-32 / ENG-32.1)

- **Context**: ATHENA v2 private host deployment operates with FastAPI/Uvicorn bound strictly to loopback `127.0.0.1:8000`, with remote ingress tunneled through Cloudflare Zero Trust (`cloudflared`). While the network perimeter is secure, application-layer defense-in-depth is required to protect loopback endpoints against local/remote request floods, CPU starvation during intensive research job execution, header spoofing, and excessive WebSocket connections. Technical debt item `ENG-32` mandates a zero-trust ingress validation and token bucket rate limiting architecture without introducing third-party dependencies (no Redis, no SQLite, no PyJWT, no slowapi).
- **Decision**:
  - **Dual-Zone Ingress Trust Model**: Partition ingress into `LOCAL_HOST` and `REMOTE_TUNNEL` zones. When `X-Athena-Tunnel-Secret` is present, it is verified against `ATHENA_TUNNEL_SECRET` using timing-safe `hmac.compare_digest` as a trusted tunnel-origin signal. Invalid or forged tunnel secret returns **403 Forbidden** (generic response; does not leak whether secret is configured). Validated tunnel requests require a non-empty, RFC-compliant `Cf-Access-Authenticated-User-Email` header, conditionally trusted after successful secret validation (**401 Unauthorized** if missing or malformed). Loopback requests without the tunnel secret are assigned `LOCAL_HOST` zone and identity `"localhost"`; any naked `Cf-Access-*` header on `LOCAL_HOST` is strictly ignored for identity resolution (`LOCAL_HOST` is strictly a host trust boundary). Direct non-loopback ingress is rejected immediately with 403 Forbidden.
  - **Bounded In-Memory Token Bucket Limiter**: Implement `TokenBucketLimiter` using monotonic time (`time.monotonic()`), strictly bounded to 2,000 keys with a 300-second idle TTL and automatic LRU/stale key eviction to guarantee zero memory leakage.
  - **6 Resource-Protection Tiers (Restored Operational Defaults)**: Classify endpoints into Tier 0 (`HEALTH`, 120/min, burst 20), Tier 1 (`STATIC_ASSET`, 300/min, burst 50), Tier 2 (`STANDARD_READ`, 120/min, burst 30), Tier 3 (`EXPENSIVE_OPERATION`, 30/min, burst 5), Tier 4 (`EXECUTION`, 6/min, burst 2), and Tier 5 (`ADMIN_MUTATION`, 20/min, burst 5). Defaults are operational starting points (not empirically derived values) and are configurable via environment variables (`ATHENA_RATE_LIMIT_<TIER>_RATE` and `ATHENA_RATE_LIMIT_<TIER>_BURST`). Inject standard rate limit headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`).
  - **Scoped Research Execution Concurrency Guard**: Restrict concurrent quantitative research submissions on `POST /api/v1/research/submit` and `POST /api/v1/campaigns/{id}/start`, returning 429 Too Many Requests with `Retry-After: 30` if any job is currently in `VALIDATING`, `GENERATING`, `RUNNING`, or `ANALYZING` state. Explicitly exempt pause, cancel, validate, and monitoring read requests. No global execution lock.
  - **WebSocket Connection Limits & Termination**: Enforce ceilings on `/ws/events` (max 5 per client identity, max 15 total system-wide). Connections exceeding limits are closed with WebSocket status code 1008 (Policy Violation) before `websocket.accept()`. Authentication semantics match HTTP.
  - **CORS Hardening**: Restrict browser cross-origin access from wildcard `*` to approved internal origins (`http://127.0.0.1:8000`, `http://localhost:8000`, `http://athena.internal:8000`, `https://athena.internal:8000`, and configurable `ATHENA_ALLOWED_ORIGINS`). Allow CORS preflight `OPTIONS` requests to bypass rate limiting and auth checks. CORS restricts browser cross-origin access; it does not provide independent CSRF protection.
  - **CSPRNG Secret Generation & Backup Exclusion**: Mandate Windows .NET `RandomNumberGenerator` for generating 256-bit cryptographic secrets, rejecting non-cryptographic generators. Store secret in `C:\ProgramData\cloudflared\` outside repo root, and enforce exclusion in `scripts/backup_athena.ps1` (`.*tunnel_secret.*`, `\.secret$`).
  - **Zero Secret Leakage & Residual Risk**: Enforce structured logging via `structlog` (`athena.security`), ensuring `ATHENA_TUNNEL_SECRET` and header values are never logged or returned in error payloads. Note that application-layer defense-in-depth does not protect against a compromised ATHENA host; a process that can read the secret from the host can forge the tunnel-origin signal and fabricate the identity header. ENG-32 does not provide OS-level process isolation.
- **Approval Status**: Implemented and ratified under ENG-32 / ENG-32.1 authorization.

---

### [2026-09-20] DL-0039: Post-v1.0 Documentation and Architectural Specification Synchronization (ENG-36)

- **Context**: Following the completion of major post-v1.0 infrastructure and research subsystems—specifically Multi-Experiment Sweep Orchestration (`ENG-11`, ADR-0007), Pure-Python Vector Diagnostic Charting & Tearsheets (`ENG-12`/`ENG-12.1`, ADR-0008), and Offsite Secondary Backup Replication (`ENG-31`, ADR-0002)—the canonical architecture documentation (`docs/02_Architecture.md`), public API references (`docs/07_API_Reference.md`), implementation roadmap (`docs/06_Implementation_Roadmap.md`), and top-level README (`README.md`) required comprehensive synchronization. An initial proposal suggested reusing the historical identifier `ENG-13`, but governance verification confirmed that historical `ENG-13` had been permanently closed during pre-v1.0 documentation synchronization (`TASK-04 / BLK-05`, commit `47f821c`). Reopening or mutating historical task identifiers violates ATHENA governance invariants.
- **Decision**:
  - **Governance Isolation (ENG-36)**: Ratified `ENG-36 — Post-v1.0 Documentation Synchronization` as the canonical task identifier. Historical `ENG-13` remains permanently closed and immutable.
  - **Architecture Specification Alignment**: Updated `docs/02_Architecture.md` to document Section 5.16 (`athena.orchestration`), expand Section 5.7 (`athena.reporting`), incorporate `athena sweep` in Section 5.9, reflect `orchestration/` in the Section 7.1 directory tree, and register `athena.orchestration` at Level 7 in the Section 7.2 layer table.
  - **Public API Reference Alignment**: Updated `docs/07_API_Reference.md` to document `SVGVisualizer` with all 10 pure-Python diagnostic chart generation methods (with exact canonical names such as `generate_cpcv_paths_svg`, `generate_sweep_parameter_scatter_svg`, `generate_sweep_dsr_diagnostic_svg`, and `render_unavailable_card`), `SweepReportBuilder`, `SweepReportGenerator`, `MultiExperimentOrchestrator`, `SweepConfig`, `TrialResult`, `SweepResult`, CLI sweep options, and sweep report REST endpoints.
  - **DSR Mathematical Rigor**: Formally codified that DSR is strictly a probability $P \in [0, 1]$ on a dedicated gauge with qualitative confidence thresholds, never a nominal Sharpe ratio or haircut value. Documented trial count penalization using $N_{\text{attempted}}$ across all started trials and Sharpe variance $V(\widehat{SR})$ strictly over valid trials ($N_{\text{valid\_sharpe}} \ge 2$).
  - **Implementation Roadmap & Backlog Synchronization**: Updated `docs/06_Implementation_Roadmap.md` with post-v1.0 milestones (v1.1-M1 through v1.1-M4) and synchronized `README.md`, `docs/V1_1_BACKLOG.md`, and `TECHNICAL_DEBT.md`.
- **Approval Status**: Ratified and implemented under ENG-36 authorization.

---

### [2026-09-20] DL-0038: Pure-Python Vector Diagnostic Charting and Unified Tearsheet Architecture (ENG-12)

- **Context**: Statistical validation engines (Walk-Forward, CPCV, Monte Carlo) and multi-experiment sweeps require visual diagnosis in tearsheets (`tearsheet.html`, `report.md`, `sweep_tearsheet.html`). Technical debt item `ENG-12` mandates rich diagnostic visualizations without adding foreign dependencies, without fabricating synthetic data, and adhering strictly to the mathematical definition of the Deflated Sharpe Ratio (DSR).
- **Decision**:
  - **Zero-Dependency Vector SVG Visualizer**: Implement `SVGVisualizer` (`src/athena/reporting/visualizer.py`) emitting clean, standalone vector SVGs for all diagnostic charts. Ban third-party plotting libraries (`matplotlib`, `seaborn`, `plotly`, `bokeh`).
  - **Strict Scientific Integrity (Zero Synthetics)**: Completely purge mock/random fallbacks. Enforce fail-closed diagnostic warning cards (`DATA_UNAVAILABLE`, `INSUFFICIENT_SAMPLE_SIZE`) for missing, empty, or non-finite series. Verified via AST testing in CI.
  - **DSR Probabilistic Semantics**: Model DSR strictly as a probability $P \in [0, 1]$ on a dedicated probabilistic gauge with qualitative confidence bands ($P < 0.50$, $0.50 \le P < 0.95$, $P \ge 0.95$). Never describe DSR as "Deflated Sharpe" or a haircut value, and never plot it on the same axis as Sharpe. Emit explicit diagnostics when $N_{\text{valid\_sharpe}} < 2$ (`INSUFFICIENT_VARIANCE_SAMPLES`).
  - **Large Series Decimation**: Apply deterministic min-max decimation (`decimate_min_max`) to time series exceeding 1,000 points, preserving peak and trough extrema without analytical distortion.
  - **Monthly Returns Compounding**: Compound monthly returns strictly from calendar-month closing equity deltas using UTC timestamps.
  - **Diagnostic Suite Expansion**: Add Walk-Forward fold timeline and chained OOS equity, CPCV quantile fan ($\le 20$ paths) and path Sharpe distribution, Monte Carlo return distribution histogram with 95% CI bands, and Sweep parameter scatter.
  - **Pipeline Unification & Sweep Reporting**: Unify `ReportGenerator` to delegate to `ResearchReportEngine` for standard backtests, and implement `SweepReportGenerator` emitting dedicated sweep tearsheets (`sweep_tearsheet.html`, `sweep_report.md`, `sweep_report.json`).
  - **Security & Sandboxing**: Enforce HTTP CSP headers (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';`), iframe sandboxing (`sandbox="allow-same-origin"`), server-side `html.escape(..., quote=True)`, and regex validation on report IDs (`^[A-Za-z0-9_-]+$`).
  - **ADR-0008**: Formally ratified and documented in `docs/decisions/ADR-0008-pure-python-vector-diagnostic-charting.md`.
- **Approval Status**: Implemented and ratified under ENG-12 mandate.

---

### [2026-09-19] DL-0037: Multi-Experiment Sweep Orchestration Architecture and DSR Accounting Contract (ENG-11)

- **Context**: Hyperparameter exploration across trading strategies requires evaluating multiple candidate configurations without data snooping or multiple testing bias. Technical debt item `ENG-11` mandates a multi-experiment grid and random search orchestrator with Deflated Sharpe Ratio (DSR) multiple testing correction, crash recovery, and catalog integration.
- **Decision**:
  - **Sequential Candidate Execution**: Enforce single-threaded sequential execution (`concurrency = 1`) to eliminate data race conditions on shared ledgers and guarantee deterministic backtest ordering.
  - **In-Memory Dataset Re-use**: Load the target dataset once into memory (`DataTable`) and inject it via `data_table_override` into `PipelineRunner`, accelerating execution while maintaining immutability.
  - **DSR Multiple Testing Accounting**: Calculate the Deflated Sharpe Ratio using $N_{\text{attempted}}$ (all started trials: completed, failed, and timed-out) passed to `trials_count`. Calculate Sharpe variance $V(\widehat{SR})$ strictly over completed trials with valid, finite Sharpe ratios ($N_{\text{valid\_sharpe}} \ge 2$). In cases with $N_{\text{attempted}} > 1$ and $N_{\text{valid\_sharpe}} < 2$, fall back to default variance $V(\widehat{SR}) = 1.0$ with `dsr_reliable = False` and diagnostic `"INSUFFICIENT_VARIANCE_SAMPLES"`.
  - **Two-Tier Guardrail Ceilings**: Enforce a 500-trial standard ceiling (strictly enforced in autonomous loop without override) and a 2000-trial absolute hard ceiling (requiring explicit `--allow-extended-trials` flag).
  - **Automated Circuit Breakers**: Abort sweeps fail-closed if 5 consecutive trials fail or if failure rate exceeds 5% after $\ge 20$ attempted trials.
  - **Atomic Checkpoint & Append-Only Ledger**: Maintain `trials.jsonl` as an append-only transaction stream and `checkpoint.json` via atomic `.tmp` file renaming. Enforce SHA-256 `sweep_config_digest` verification on resume.
  - **Candidate Artifact Isolation & Catalog Auto-Registration**: Store candidate artifacts in `artifacts/sweeps/<sweep_id>/trials/<trial_id>/` and register completed backtests into the global `ExperimentRegistry` (`artifacts/catalog/registry.json`).
  - **ADR-0007**: Formally ratified and documented in `docs/decisions/ADR-0007-multi-experiment-sweep-orchestration-and-dsr-contract.md`.
- **Approval Status**: Implemented and ratified under ENG-11 mandate.

---

### [2026-09-17] DL-0036: Formal Ratification of Dual Version Semantics (Model A) (TASK-10)

- **Decision**: ATHENA formally adopts Model A — Dual Version Semantics.
- **Context**: The platform release milestone is `v1.0.0` while the Python package and architecture generation are `2.0.0`. A repository integrity and version governance audit (`TASK-09`) mapped all version surfaces and established the decision space for post-v1.0 repository governance.
- **Evidence**:
  - Package version `2.0.0` existed from repository foundation commit `67041368eb130eb7552869a028679f9dd012fbca` (which simultaneously bore Git tag `v0.1.0`).
  - Foundational architecture documentation (`docs/00_README.md` through `docs/09_QA_Handbook.md`) explicitly identifies "ATHENA v2" as the architecture generation.
  - Internal API, UI, backup, and reporting surfaces consistently declare or assert `2.0.0` across operational code and test contracts (`test_workspace_ui.py`, `test_backup_restore.py`, `test_reporting_enhancement.py`).
  - `v1.0.0` was introduced as the first formal integrated platform milestone release tag (`TASK-06`).
  - Changing all package-derived surfaces to `1.0.0` would constitute an unnecessary breaking migration rather than an error correction.
- **Alternatives Considered**:
  - *MODEL A (Ratified)*: Platform `v1.x` Git milestone releases + Package `2.0.0` architecture generation.
  - *MODEL B (Rejected)*: Unify everything around `v1.x`. Requires coordinated metadata, API, UI, reporting, and test suite migration.
  - *MODEL C (Rejected)*: Advance future platform releases directly to `v2.x`. Breaks the established platform milestone release sequence.
- **Trade-offs**:
  - *MODEL A*:
    - *Pros*: Preserves historical package semantics; avoids unnecessary API/UI/reporting migration; preserves existing test contracts; keeps architecture generation explicit.
    - *Cons*: Two version numbers require documentation; contributors must understand platform release vs package version.
  - *MODEL B*:
    - *Pros*: Simpler external versioning (1:1 tag-to-package parity).
    - *Cons*: Requires coordinated metadata/API/UI/reporting migration; risks unnecessary contract churn; downgrades package version.
  - *MODEL C*:
    - *Pros*: Aligns platform and architecture generation.
    - *Cons*: Changes established platform milestone convention; skips v1.x operational progression.
- **Final Decision**: MODEL A — Dual Version Semantics formally selected and ratified by project owner.
- **Approval Status**: Implemented and ratified under TASK-10 mandate.

---

### [2026-09-16] DL-0035: Alignment of Repository Licensing Metadata to MIT License (TASK-05)

- **Context**: The Independent Final Release, Security, and Governance Audit identified an inconsistency between the root `LICENSE` file (which grants the MIT License, matched by `CITATION.cff` and `README.md`) and `pyproject.toml` (which declared `license = {text = "Proprietary / Institutional"}`). This created an ambiguous repository licensing declaration prior to v1.0 release tagging.
- **Decision**:
  - **Authoritative License Determination**: Confirmed from repository historical evidence that the MIT License has been the intended and granted open-source license since the initial commit (`67041368eb130eb7552869a028679f9dd012fbca`), as documented by `LICENSE`, `CITATION.cff` (`license: MIT`), and `README.md` (`![License](https://img.shields.io/badge/license-MIT-green.svg)` and Section 14). The `pyproject.toml` entry was an unaligned initial project scaffolding placeholder.
  - **Minimum Necessary Change**: Aligned `pyproject.toml` PEP 621 license field to `license = {text = "MIT"}`.
  - **Zero Code or Research Impact**: No source code, research models, datasets, or dependencies were altered.
- **Approval Status**: Implemented and ratified under TASK-05 mandate.

---

### [2026-09-15] DL-0034: Formalization of Dataset Corpus Availability States and Research Safety Firewall (BLK-03 / TASK-03)

- **Context**: The Final Integration & Maturity Audit (`docs/FINAL_INTEGRATION_MATURITY_AUDIT.md`) identified issue `BLK-03 — MEDIUM`: ATHENA's 24-cell target research corpus (4 symbols × 6 timeframes) contained 18 valid MT5 datasets and 6 combinations with unpopulated 0-byte placeholders. ATHENA scientific governance strictly forbids synthetic data generation or arbitrary proxy substitutions, and requires that dataset availability be made machine-readable and fail-closed.
- **Decision**:
  - **Canonical 24-Cell Target Matrix**: Formally registered the authoritative 24-cell matrix in `datasets/registry/registry.json` via `CorpusManifest` (`version: 3.0`). Explicitly classified the 18 available datasets (`DS_000001` to `DS_000018`) as `status: AVAILABLE`, `research_eligible: true` backed by verified ZSTD Parquet tables and cryptographic SHA-256 hashes.
  - **Formal Classification of 6 Missing Datasets**: Formally classified the 6 unavailable combinations (`EURUSD` 15m/1h/4h, `GBPUSD` 1m, `USDJPY` 1m/5m) as `status: UNAVAILABLE`, `reason: SOURCE_EXPORT_MISSING`, and `research_eligible: false`. Documented as pending real institutional broker exports (`TECHNICAL_DEBT.md` ENG-35), not software defects.
  - **Fail-Closed Research Safety Firewall**: Introduced `DatasetUnavailableError` in `athena.core.exceptions`. Implemented `DatasetService.validate_for_research()` and enforced fail-closed validation in `ResearchExecutionEngine`: any experiment targeting an unavailable or missing dataset immediately transitions to `ResearchJobStatus.FAILED`, preventing empty statistics or silent substitutions.
  - **Zero-Byte Ingestion Safeguard**: Enforced immediate rejection with `DataIngestionError` in `DatasetService.import_dataset` if an imported file is 0 bytes.
  - **REST API & UI Inspector**: Exposed `GET /api/v1/datasets/corpus` and added interactive Target Corpus Matrix Inspector modal in `datasets.js` with real-time status badges.
  - **Testing**: Added 11 unit/regression tests in `tests/unit/test_dataset_corpus_formalization.py`. All 665 repository tests pass cleanly (100% green); mypy strict clean (217 files); ruff check clean.
- **Approval Status**: Implemented and ratified under TASK-03 mandate.

---

### [2026-09-15] DL-0033: Workspace UI Placeholder View Cleanup & Live API Wiring (BLK-02 / TASK-02)

- **Context**: The Final Integration & Maturity Audit (`docs/FINAL_INTEGRATION_MATURITY_AUDIT.md`) identified issue `BLK-02 — MEDIUM`: six auxiliary UI views in the ATHENA Workspace SPA (`artifacts.js`, `reports.js`, `comparison.js`, `compute.js`, `progress.js`, `search.js`) rendered static placeholder templates or simulated data. ATHENA's core engineering principle requires that "ATHENA must never look more complete than it actually is. A cleanly hidden unsupported capability is preferable to a beautiful fake feature."
- **Decision**:
  - **`comparison.js` (Wired)**: Eliminated hardcoded experiments (`EXP_0001`, `EXP_0002`) and fabricated Sharpe/DSR numbers. Wired to live endpoints: fetches available experiments from `/api/v1/experiments` with multi-select checkboxes and calls `POST /api/v1/experiments/compare` to render real side-by-side metric tables and identify the best performer.
  - **`compute.js` (De-emphasized / Honest Informational View)**: Eliminated fake trial capacity and thread allocation meters ("100 Trials", "18/100"). ATHENA has no compute budgeting API. Removed `#/compute` link from sidebar navigation (`index.html`). Replaced view content with an honest informational description of the private local host execution model.
  - **`reports.js` (Wired)**: Replaced static text and formulas with real report fetching. Connects to `/api/v1/experiments` to populate an experiment selector, toggles between Executive Markdown Report (`/api/v1/reports/markdown/{id}`) and Visual HTML Tearsheet (`/api/v1/reports/tearsheet/{id}`), and supports local report downloads.
  - **`artifacts.js` (Wired)**: Replaced static directory path strings with live storage endpoints. Lists real on-disk artifact files from `/api/v1/storage/artifacts/{id}`, streams file previews (JSON, MD, Parquet metadata) via `/view`, and provides a live "Verify Checksums" button calling `/api/v1/storage/verify/{id}` with SHA-256 and reproducibility validation.
  - **`progress.js` (Wired)**: Replaced static mockup log entries with live WebSocket event streaming. Enhanced `wsClient` in `ws.js` with listener subscription (`subscribe(fn)`), dynamic event logging, connection state badges, ping server controls, and clear stream capabilities.
  - **`search.js` (Wired)**: Wired search input to debounced live querying against `/api/v1/experiments?query=...`, rendering real matching experiments with metrics and direct navigation links.
  - **Navigation Polish**: Removed duplicate `#/campaigns` entry ("Campaign Dashboard" line 120) and removed unsupported `#/compute` link from the sidebar in `index.html`.
  - **Client Export Fix**: Exported `api` (`get`, `post`), `apiClient`, and `AthenaApiClient` from `src/athena/workspace/static/js/api_client.js` to eliminate runtime module import errors across workspace components.
  - **Testing**: Added 4 unit tests in `tests/unit/test_workspace_ui.py` asserting clean component serving, absence of forbidden fake placeholder strings, navigation deduplication, and client exports. Full test suite passes 654/654 (1 deselected); mypy strict clean (217 files); ruff check clean; git diff --check clean.
- **Approval Status**: Implemented and ratified under TASK-02 mandate.

---

### [2026-09-15] DL-0032: R002 Empirical Study Closure & Independent Scientific Audit Ratification

- **Context**: The real-corpus empirical execution of ATHENA Research Program R002 (*Intraday Session Volatility Hierarchy, Directional Pairwise Contrasts, and Scale Invariance Across Asset Classes*) was completed in Mode B on authorized commit `1619a6452af1d854eb2fe09b3f327408f305c1e9` (`Execution ID: R002_MODE_B_1789443213`). An independent forensic post-execution scientific audit was conducted to verify data isolation, test mathematics, multiple-testing governance, and inferential claim boundaries.
- **Decision**:
  - **Empirical Execution & Independent Replication Verified**: All 14 registered Parquet datasets (4 XAUUSD, 2 EURUSD, 3 GBPUSD, 2 USDJPY confirmatory; 3 4H secondary) were processed with 100% cryptographic integrity. Recomputed all 33 confirmatory hypothesis tests, all 9 secondary 4H tests, the step-down Holm-Bonferroni adjustment, and all 4 robustness gates directly from raw Parquet with zero discrepancies.
  - **Confirmatory Findings ($M=33, \alpha=0.01$)**: 22 / 33 tests reject the null hypothesis at $p_{\text{adj}} < 0.01$. London > Asian is significant across 11/11 datasets (100%); NY > Asian is significant in 9/11 datasets; London vs NY is significant in 6/11 datasets.
  - **Gate 2 Scientific Qualification (Multi-Resolution Extremum Consistency)**: Formally reclassified Gate 2 from an empirical test of physical "timeframe scale invariance" to a non-independent computational diagnostic of extremum consistency under candle aggregation. Confirmed that session extrema $(\max(H), \min(L), \text{Open})$ over fixed 8-hour windows are mathematically invariant across 1M, 5M, 15M, and 1H candles when data is complete. Gate 2 PASS is retained as a computational consistency check, not independent empirical evidence of market scale invariance.
  - **Secondary 4H Exploratory Bounds**: Softened narrative claims regarding 4H data from "proving macroscopic session range stability" to "directionally consistent secondary exploratory evidence." Preserved 4H isolation outside the primary Holm family.
  - **Defect Registry & Future Improvements**: Logged DEF-R002-04 (Day-0 ATR contemporaneous fallback) as a future pre-sample warm-up improvement.
  - **Scientific Claim Firewall**: Maintained strict exclusion of trading alpha, commercial profitability, directional predictability, and market efficiency claims.
  - **Audit Verdict & Program Conclusion**: Formally accepted independent scientific audit verdict: **`PASS WITH SCIENTIFIC QUALIFICATIONS`** (`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`), published final research summary (`docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md`), and scientifically concluded Research Program R002.
- **Approval Status**: Ratified and scientifically concluded under human governance.

---

### [2026-09-14] DL-0029: R001 Empirical Study Closure & Scientific Audit Ratification

- **Context**: The first real-corpus empirical execution of ATHENA Research Program R001 (Market Session Structure) was completed in Mode B on authorized commit `95f8425724f42efebb449e83b7d10d499b6508e0` across all 14 eligible intraday datasets. A comprehensive independent scientific audit was performed to verify cryptographic provenance, test mathematics, multiple-testing adjustments, and inferential claim boundaries.
- **Decision**:
  - **Empirical Execution Completed**: All 14 eligible intraday Parquet datasets (5 XAUUSD, 2 EURUSD, 4 GBPUSD, 3 USDJPY) were processed with 100% data integrity (14/14 Parquet SHA-256 matches verified, zero synthetic fallback, zero external API calls).
  - **Family A ($M=70$) Independent Holm Verification**: Confirmed fixed $M=70$ Holm-Bonferroni FWER step-down at $\alpha=0.01$. Independent recomputation verified 19 / 70 globally significant units (14 H1, 5 H4). 37 units were non-significant, and 14 units were classified as `INSUFFICIENT_DATA` (H5).
  - **Family B ($M=42$) Independent BH Verification**: Confirmed fixed $M=42$ Benjamini-Hochberg FDR step-up at $q^*=0.05$ across all 42 session transitions. 0 / 42 units were statistically significant (lowest raw $p=0.008033$, BH-adjusted $p=0.0675 > 0.05$).
  - **Hypothesis Verdicts**:
    - *H1 (Session Volatility Rank Heterogeneity)*: Supported with limitation (`MODERATE EVIDENCE`). Rejects null across 14/14 datasets, passes Gates 3 & 4; Gates 1 & 2 returned `NOT_EVALUABLE` due to non-directional omnibus statistics.
    - *H2 (SDER)*: Failure to reject null across 14/14 datasets (`NO EVIDENCE`).
    - *H3 (Reversal Frequency)*: Failure to reject null across 14/14 datasets (`NO EVIDENCE`).
    - *H4 (Breakout Frequency)*: Supported with limitation (Gold-specific). Rejects null in 5/5 XAUUSD datasets, but fails global FWER in Forex and fails temporal/volatility robustness (`NO EVIDENCE` under overall 4-gate framework).
    - *H5 (PBER Follow-Through)*: Preserved as `INSUFFICIENT_DATA` (14/14 datasets) under pre-registered strict 2-hour window definition without zero imputation or synthetic data generation.
  - **Family B Narrative Overclaim Corrected**: Corrected the narrative over-extension claiming that 0/42 non-significant tests "confirms efficient market random walk dynamics". Replaced with the scientifically qualified statement that data fail to reject directional independence, which does not prove EMH, random walk, or absence of nonlinear dependencies.
  - **Audit Verdict**: Formally accepted independent scientific audit verdict: **`PASS WITH SCIENTIFIC QUALIFICATIONS`** (`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`) and published final scientific summary (`docs/research/R001_FINAL_SCIENTIFIC_SUMMARY.md`).
  - **Program Milestone**: Tagged `r001-empirical-complete` and formally closed Research Program R001.
- **Approval Status**: Ratified and closed under human authorization.

---

### [2026-09-11] DL-0028: R001 Final Methodology Closure & Multi-Family Engine Implementation

- **Context**: Following human scientific ratification of methodology choices (B-DEC-01=A, B-DEC-02=A, C-DEC-01=A, R-DEC-01=B, R-DEC-02=A) and closure of associated gaps (B-GAP-01/02, C-GAP-01/02/03), the quarantined Family B, Family C, and Robustness components of the ATHENA R001 Market Session Structure research program were formally implemented under strict scientific governance without modifying the frozen specification file `docs/research/R001_MARKET_SESSION_STRUCTURE.md`.
- **Decision**:
  - **Methodology Annex (`docs/research/R001_METHODOLOGY_ANNEX.md`)**: Created comprehensive methodology annex formally documenting ratified mathematical contracts, statistical definitions, multiplicity bounds, and Section 10 Decision Framework rules, strictly demarcating frozen specifications, human ratifications, and engineering implementation details.
  - **Family B Directional Transmission Engine (`transitions.py`, `stats.py`)**: Implemented `FamilyBTransitionEngine` and `directional_contingency_test`. Evaluates directional signs ($Close - Open$) across 3 transitions: intraday Asia $\to$ London, intraday London $\to$ NY, and cross-day NY $\to$ Asia (enforcing strict calendar day adjacency $D_{i+1} - D_i == 1$ day, excluding Friday $\to$ Monday weekends and midweek holiday gaps). Assembles $2 \times 2$ contingency tables with pairwise exclusion of zero-return sessions and explicit $N_{\text{zero}}$ recording. Uses Pearson Chi-Square with Yates continuity correction ($df=1$) when all expected counts $E_{ij} \ge 5$, falling back to two-tailed Fisher's Exact test when any $E_{ij} < 5$. Computes Odds Ratio with Haldane-Anscombe $+0.5$ correction for zero cells, Woolf 95% CI, and $\phi$ coefficient. Evaluates all 42 secondary transition units (14 datasets $\times$ 3 transitions) under fixed $M=42$ Benjamini-Hochberg FDR control at $q^* = 0.05$.
  - **Family C Exploratory Sensitivity Engine (`sensitivity.py`)**: Implemented `FamilyCSensitivityEngine` enforcing a strict descriptive firewall (`p_values_excluded: True`, no hypothesis tests, no alpha). Implemented multi-horizon PBER for authorized horizons of exactly 1 hour and 4 hours (with fail-closed $NO\_BREAKOUT \ne 0.0$ returning `None`). Implemented canonical boundary perturbations ($\pm 15\text{m}, \pm 30\text{m}, \pm 60\text{m}$) for H1 (normalized range) and H4 (Asian range breach frequency) on the highest-resolution native timeframe per symbol (XAUUSD M1, EURUSD M1, GBPUSD M5, USDJPY M15), preserving Open normalization.
  - **Robustness 4-Gate Discrete Matrix (`robustness.py`, `models.py`)**: Replaced all arbitrary continuous percentage scoring with discrete, pass/fail 4-gate evaluations across H1..H5:
    - *Gate 1 (Cross-Symbol Generalization)*: Requires sign concordance on $\ge 3/4$ market symbols.
    - *Gate 2 (Timeframe Scale Stability)*: Requires preservation of effect across timeframe resolutions.
    - *Gate 3 (Temporal Sub-Period Stability)*: Evaluates chronological first 50% vs second 50% half-split; requires identical effect sign and magnitude within $\pm 25\%$ on $\ge 75\%$ of datasets.
    - *Gate 4 (Volatility Regime Stability)*: Computes daily Wilder $\text{ATR}_{14}$ with lag-1 classification into Low/Medium/High empirical terciles; requires effect sign preservation on $\ge 75\%$ of datasets.
    - *Section 10 Decision Framework*: Maps gate outcomes to categorical verdicts: `STRONG EVIDENCE`, `MODERATE EVIDENCE`, `WEAK / EXPLORATORY`, `NON-ROBUST`, `NO EVIDENCE`, `CONTRADICTED`.
  - **Controlled Synthetic Test Suite (`tests/research/test_r001_methodology_closure.py`)**: Added 9 rigorous test functions validating all ratified statistical algorithms, edge cases, zero cells, and gate criteria.
- **Alternatives Considered**:
  - *Continuous percentage weighting in Robustness*: Rejected by human governance (R-DEC-01=B) because arbitrary linear weights lack inferential foundations.
  - *Treating Family C as confirmatory secondary hypotheses*: Rejected by human governance (C-DEC-01=A) to prevent uncontrolled multiplicity inflation.
- **Approval Status**: Implemented under authorized methodology closure prompt. Real-corpus inference remains zero.

---

### [2026-09-11] DL-0027: R001 Phase 6 Blocker Corrections — Fixed-M Multi-Family Architecture & Fail-Closed Provenance Gate

- **Context**: Forensic acceptance audit of R001 Phase 6 returned a RED verdict due to 5 blockers: (1) dynamic shrinkage of Family A Holm FWER multiplier ($M < 70$) via `valid_indices` filtering, (2) fabricated mock values (`"0.95"`, `"STABLE"`, `"CONSISTENT"`, `split_pass=True`, `atr_pass=True`) and ungrounded 70/50/30 scoring in Family C/robustness, (3) ad-hoc/degenerate Family B transition logic (e.g. Asia $\to$ London breakout McNemar test on an incomplete reference range), (4) disconnected empirical provenance verifier and Mode B synthetic fallback, and (5) test file linter violations.
- **Decision**:
  - **Fixed Family A $M=70$ Holm-Bonferroni FWER Step-Down (`runner.py`)**: Implemented `adjust_family_a_holm` enforcing fixed $M=70$ (and $M=5$ for local Family A). All 70 units are preserved in canonical order. Valid units pass their raw asymptotic $p$-values. Non-valid units (`INSUFFICIENT_DATA`, `DEGENERATE`, `INVALID_INPUT`) use $p=1.0$ placeholders for sorting and rank denominators, strictly preserving their original status and preventing unavailable units from rejecting (`is_significant_global = False`). Non-finite or out-of-bounds p-values fail closed with `ValueError`.
  - **Fixed Family B $M=42$ BH-FDR Infrastructure (`orchestrator.py`, `models.py`)**: Quarantined unapproved transition mathematics. All 42 secondary transition units are explicitly typed as `NOT_IMPLEMENTED_PENDING_METHOD_DECISION` with raw $p=1.0$ and pending reason metadata. Built `adjust_family_b_bh` enforcing fixed $M=42$ Benjamini-Hochberg step-up adjustment where non-valid units cannot reject.
  - **Removal of Fabricated Family C & Robustness Values (`orchestrator.py`, `models.py`)**: Removed all hardcoded mock strings and booleans. Set status to `NOT_IMPLEMENTED_PENDING_METHOD_DECISION` and suppressed unauthorized 70%/50%/30% verdict scoring.
  - **Real Mode B Execution Architecture (`orchestrator.py`, `provenance.py`)**: Replaced synthetic fallback with authoritative registry resolution of `FROZEN_R001_DATASET_SPECS` (14 datasets from Section 3 of frozen spec v3.1.0). Mode B dynamically verifies clean Git working tree (dirty working tree strictly prohibited), verifies frozen spec and registry SHA-256 hashes, validates exact dataset ID, symbol, and timeframe, strictly excludes D1/1D datasets, verifies physical file existence and SHA-256 checksums against registry, loads immutable Parquet, validates data contract schema/UTC timestamps/ordering/duplicates, constructs trading-day session blocks, executes hypothesis engines, and attaches complete provenance metadata.
  - **Status-Aware Reporting (`reporting.py`)**: Added `Status` columns to Layer 2 and Layer 4 report tables. `INSUFFICIENT_DATA`, `DEGENERATE`, `INVALID_INPUT`, and `NOT_IMPLEMENTED_PENDING_METHOD_DECISION` are rendered visibly (e.g. `1.0000 [INSUFFICIENTDATA]`) and never masquerade as empirical null evidence. Global confirmatory synthesis is explicitly suppressed when non-valid units exist.
- **Alternatives Considered**:
  - *Dynamic $M = \text{len}(\text{valid})$ filtering*: Rejected because it dilutes the FWER penalty threshold ($\frac{\alpha}{m_{\text{valid}}} > \frac{\alpha}{70}$) and violates pre-registered confirmatory error control.
  - *Inventing replacement Family B transition tests*: Rejected because scientific methodology must be approved by human governance in the frozen specification, not invented by the implementation agent.
  - *Mode A synthetic fallback in Mode B*: Rejected because empirical research pipelines must fail closed rather than silently substituting synthetic data.
- **Trade-offs**: Global confirmatory synthesis is suppressed until human governance resolves Family B, Family C, and robustness aggregation methodology.
- **Approval Status**: Blocker corrections implemented under authorized correction mandate. Methodology decisions remain deferred to next governance phase.

---

### [2026-09-09] DL-0017: R001 H4 Asian Range Breakout Statistical Engine Correction

- **Context**: In Phase 3, Hypothesis H4 evaluates Asian reference range breakout frequency across session windows. Because the Asian session (`00:00–08:00 UTC`) defines the reference high/low range, bars inside the Asian window cannot break their own incomplete range (`Asian breakout ≡ 0.0`). Running a 3-treatment Cochran's Q test across `[Asian, London, NY]` when the Asian column is deterministically zero is statistically invalid (distorts variance structure, forces $df=2$ on a $k=2$ active evaluative system, and tests an invalid null hypothesis $p_{\text{Lon}}=p_{\text{NY}}=0$).
- **Decision**:
  - Corrected `H4Engine.evaluate_matrix` in `src/athena/research/r001/hypotheses.py` to evaluate the 2 active evaluative sessions: **London vs New York** ($k=2$) using McNemar's paired binary test with degrees of freedom $df=1$.
  - Preserved the structural firewall invariant `Asian breakout == 0.0`.
  - Corrected `R001CategoricalMCValidator.permute_session_labels` ($MC_3$) for H4 to hold column 0 (`Asian`) strictly at `0.0` while permuting only columns 1 and 2 (`London` and `NY`) within each trading day row.
  - Updated Monte Carlo null ($MC_1$) and power ($MC_2$) simulation schemes for H4 to simulate `[0.0, null_prob, null_prob]`, evaluating against the $df=1$ London-vs-NY engine.
- **Impact**: Restores 100% statistical rigor and mathematical validity to H4 without modifying the frozen scientific specification or introducing invalid test statistics.

---

### [2026-09-09] DL-0016: R001 Phase 3 Categorical Statistical Engine & Monte Carlo Validation

- **Context**: R001 Phase 3 requires categorical statistical engines for H3 (reversal frequency) and H4 (Asian range breakout frequency), as well as a methodological Monte Carlo validation layer (MC-1 to MC-5).
- **Decision**:
  - Implemented `cochran_q_test` (omnibus test for matched binary samples) and `mcnemar_test` (paired binary post-hoc test with exact binomial and asymptotic chi-square with Edwards continuity correction) in `src/athena/research/r001/stats.py`.
  - Implemented `H3Engine` and `H4Engine` in `src/athena/research/r001/hypotheses.py` with Holm-Bonferroni FWER post-hoc pairwise adjustments.
  - Enforced Asian range breakout firewall invariant in H4 (Asian session breakout indicator forced to 0).
  - Built dedicated `R001CategoricalMCValidator` and `R001CategoricalMCResult` inside `r001/hypotheses.py` rather than altering generic ATHENA `MonteCarloValidator` (which operates on portfolio 1D return series).
  - Enforced block-preserving session label permutation (MC-3) shuffling columns independently within each trading day row, preserving trading day dependency structures (R_i).
- **Impact**: Provides 100% mathematically validated categorical inferential engines and a deterministic methodological validation layer for R001 without altering generic ATHENA architecture.

---

### [2026-07-31] DL-0001: Foundation Architecture Freeze (ENG-00)

- **Context**: The Phase 1 Foundation Release (`v0.1.0`) was completed and approved. Before initiating code modifications or refactoring in Phase 2, a complete baseline architecture snapshot and technical debt registry must be frozen.
- **Decision**:
  - Created `docs/Architecture_Baseline_v0.1.0.md` detailing package tree, 9-Level Layered Architecture dependency rules, module responsibilities, public API map, and extension points.
  - Created `TECHNICAL_DEBT.md` to track backlog items ENG-00 through ENG-09.
  - Created `docs/DECISION_LOG.md` for lightweight decision tracking.
- **Impact**: Establishes a formal baseline for Phase 2 hardening work.

---

### [2026-07-31] DL-0002: One-Task-At-A-Time Hardening Workflow

- **Context**: To maintain rigorous code quality and prevent regressions, all hardening items must be implemented sequentially.
- **Decision**:
  - Strictly enforce 1 backlog item per iteration workflow.
  - Each item requires analysis, proposal, explicit approval, implementation, test verification (`pytest`), documentation update, Conventional Commit, and backlog registry update.
- **Impact**: Guarantees zero unapproved changes and clean git commit history.

---

### [2026-07-31] DL-0003: Relocate PipelineRunner to athena.runner (ENG-01)

- **Context**: `PipelineRunner` was located in `src/athena/core/runner.py` and exported by `src/athena/core/__init__.py`. Importing `athena.core` forced Level 0 to load Level 1–7 subpackages, breaching Level 0 self-containment.
- **Decision**:
  - Moved `runner.py` to `src/athena/runner.py` (Level 8).
  - Deleted `src/athena/core/runner.py`.
  - Removed `PipelineRunner` from `src/athena/core/__init__.py`.
  - Updated imports in `src/athena/cli.py`, `src/athena/__init__.py`, and `tests/unit/test_runner_cli.py`.
- **Impact**: Restores 100% self-contained Layer 0 isolation as mandated by ADR-0002.

---

### [2026-07-31] DL-0004: Config-Driven PipelineRunner via Registries (ENG-02)

- **Context**: `PipelineRunner` hardcoded feature transformer instances and used string matching (`if "trend" in strategy_name...`) to instantiate strategies, preventing external plugin extensions.
- **Decision**:
  - Exported `FEATURE_TRANSFORMER_REGISTRY` in `athena.features` and registered standard transformers (`FractionalDiffTransformer`, `RollingZScoreTransformer`, `RollingVolatilityTransformer`, `RSIFeatureTransformer`, `ATRFeatureTransformer`).
  - Exported `STRATEGY_REGISTRY` in `athena.strategy` and registered reference strategies (`MeanReversionStrategy`, `TrendFollowingStrategy`).
  - Refactored `PipelineRunner.execute_experiment()` to dynamically look up transformer classes and strategy classes from registries using `t_cfg.name` and `exp_config.strategy.class_name`, instantiating them with `**parameters`.
- **Impact**: Eliminates hardcoded component selection in `PipelineRunner`. Allows future feature and strategy plugins to work seamlessly without modifying runner code.

---

### [2026-07-31] DL-0005: Elimination of Silent Exceptions in Zero-Leakage Audit (ENG-03)

- **Context**: `FeaturePipeline._verify_zero_leakage()` caught `Exception` and executed `return`, silently ignoring calculation failures on synthetic perturbed data and allowing flawed transformers to pass zero-leakage verification.
- **Decision**:
  - Replaced `except Exception: return` with `except Exception as err: raise FeatureCalculationError(...) from err`.
  - Guaranteed that any transformer failure during zero-leakage audit explicitly fails the feature pipeline rather than passing silently.
- **Impact**: Restores 100% research integrity in the zero look-ahead bias audit engine. Zero silent failures remain across the ATHENA codebase.

---

### [2026-07-31] DL-0006: Synchronization of Machine-Readable Dependency Bounds (ENG-04)

- **Context**: `pyproject.toml` lacked `typer` runtime dependency declaration and contained open-ended minimum version bounds without upper limits, creating potential CI drift and unannounced major breaking change risks.
- **Decision**:
  - Established `pyproject.toml` as single PEP 621 machine-readable source of truth with Major Bounded SemVer ranges (`pkg>=X.Y.Z,<(X+1).0.0`).
  - Added `"typer>=0.12.0,<1.0.0"` to runtime dependencies.
  - Synchronized ADR-0001 and `docs/05_Technical_Requirements.md`.
  - Updated `.github/workflows/ci.yml` to install dependencies via `pip install -e .[dev]`.
  - Authored institutional policy `docs/DEPENDENCY_POLICY.md`.
- **Impact**: Guarantees scientific repeatability, protects CI builds from upstream breaking changes, and enforces zero documentation drift.

---

### [2026-07-31] DL-0007: Mandatory Explicit Trade Side Enforcement (ENG-05)

- **Context**: Allowing default values for execution side (such as defaulting to `BUY`) in domain models introduces dangerous silent trade direction errors during order routing and backtesting.
- **Decision**:
  - Enforced `side: TradeSide = Field(...)` in `Trade` and `Order` models with zero default values.
  - Added negative schema validation unit tests asserting Pydantic `ValidationError` for invalid strings (`"LONG"`, `"INVALID"`), empty strings (`""`), `None`, integers (`123`), and omitted arguments.
  - Authored institutional reference `docs/ARCHITECTURE_INVARIANTS.md` containing research integrity and system invariants.
- **Impact**: Eliminates implicit trade direction assumptions. Enforces fail-fast schema safety across order routing and backtest execution pipelines.

---

### [2026-07-31] DL-0008: Vectorized Sliding Window Feature Transformer Architecture (ENG-06)

- **Context**: Standard feature transformers (`FractionalDiff`, `RollingVolatility`, `RollingZScore`, `RSI`, `ATR`) used scalar Python `for` loops, creating performance bottlenecks (~19.4 seconds for 100,000 bars).
- **Decision**:
  - Refactored all 5 feature transformers in `src/athena/features/transformers.py` to use 2D zero-copy NumPy sliding window views (`np.lib.stride_tricks.sliding_window_view`) and matrix multiplication (`@`).
  - Added numerical equivalence unit test `test_vectorized_transformers_numerical_equivalence` in `tests/unit/test_features.py`.
- **Impact**: Reduced total feature calculation time from 19.42s to 0.049s (average ~400x speedup) on 100,000 OHLCV bars while guaranteeing 100% numerical equivalence and zero breaking API changes.

---

### [2026-07-31] DL-0009: Property-Based Testing Integration via Hypothesis (ENG-07)

- **Context**: Static unit tests execute on fixed inputs, missing boundary conditions, stochastic floating-point edge cases, or zero volatility scenarios.
- **Decision**:
  - Integrated `hypothesis` generative property tests across 6 invariant categories: Domain Invariants, Mathematical Invariants, Shape Invariants, Temporal Invariants, Numerical Stability, and Determinism.
  - Published institutional guides `docs/TESTING_STRATEGY.md` and `docs/PERFORMANCE_HISTORY.md`.
- **Impact**: Stress-tests all domain models and feature transformers against hundreds of randomized time-series inputs per test run, guaranteeing mathematical safety under stochastic market data.

---

### [2026-08-01] DL-0010: Walk Forward Validation Engine Architecture (ENG-08)

- **Context**: Evaluating quantitative strategies on a single static backtest window induces severe overfitting and parameter data mining bias.
- **Decision**:
  - Implemented `WalkForwardValidator` in `athena.validation.walk_forward` inheriting from `AbstractValidator`.
  - Supported `ROLLING`, `ANCHORED`, and `EXPANDING` window expansion modes using zero-copy PyArrow table slicing.
  - Implemented out-of-sample (OOS) equity curve continuous rebasing and aggregate PSR/DSR hypothesis testing calculations.
- **Impact**: Enables multi-fold out-of-sample backtest validation without temporal data leakage.

---

### [2026-08-01] DL-0011: CPCV Research Engine & VALIDATOR_REGISTRY Architecture (ENG-09)

- **Context**: `PipelineRunner` previously relied on fixed validation logic, preventing multi-combination Purged Cross-Validation (CPCV) execution without hardcoded branching in Level 8.
- **Decision**:
  - Refactored `CombinatorialPurgedCV` into `CPCVSplitter`, `CPCVPathReconstructor`, and `CPCVValidator` inheriting from `AbstractValidator`.
  - Introduced `VALIDATOR_REGISTRY` and factory method `create_validator(config: ValidationConfig)` in `athena.validation`.
  - Refactored `PipelineRunner.execute_experiment()` to resolve and execute validators polymorphically via `create_validator()`.
- **Impact**: Enables $N$-choose-$k$ Combinatorial Purged Cross-Validation with continuous OOS path reconstruction ($N_{\text{paths}} = \binom{N-1}{k-1}$) while eliminating all validator-specific branching in `PipelineRunner`.

---

### [2026-08-01] DL-0012: Monte Carlo Validation Engine & Stochastic Resampling (ENG-10)

- **Context**: Out-of-sample equity path evaluations need statistical distribution confidence bounds ($P_5, P_{50}, P_{95}$), loss probability estimations, and stationary time-series autocorrelation preservation.
- **Decision**:
  - Implemented `MonteCarloValidator`, `MonteCarloResampler`, and `MonteCarloResult` in `src/athena/validation/monte_carlo.py` inheriting from `AbstractValidator`.
  - Supported `trade_shuffle`, `bootstrap`, and Politis & Romano (1994) `stationary_bootstrap` with geometric block lengths.
  - Registered `"monte_carlo"` in `VALIDATOR_REGISTRY` and `create_validator()`.
- **Impact**: Provides institutional-grade stochastic resampling validation with zero NaN statistics, deterministic random seeding, and full confidence interval quantiles.

---

### [2026-08-07] DL-0013: Campaign Manager Control Center & Test Isolation (ENG-14)

- **Context**: ATHENA v3 Sprint 2 Part 5 introduces Research Campaigns grouping 10-500 experiments into a single unified mission. REST API response contracts needed pagination alignment and background execution required test thread isolation.
- **Decision**:
  - Implemented `Campaign` model (`src/athena/models/campaign.py`) and `ResearchExecutionEngine` campaign lifecycle control (`src/athena/research/execution.py`).
  - Standardized `/api/v1/campaigns` REST API response contract to return workspace paginated wrapper `{"items": [...], "total": N}`.
  - Added optional `submit_jobs: bool = True` parameter to `start_campaign` and `resume_campaign` engine methods and FastAPI query endpoints (`?submit_jobs=false`), allowing fast unit & REST integration tests to verify state transitions without launching heavy background backtest worker threads.
- **Impact**: Provides instant UI campaign management with sub-millisecond query benchmark (<0.5ms) and 100% clean, fast test suite execution (319/319 tests passing).

---

### [2026-09-06] DL-0014: Autonomous Research Loop Regression Audit & Hardening (ENG-15)

- **Context**: A critical correctness, security, and scientific integrity audit of Task 3 (`a202761`) revealed 8 defects across dataset resolution, synthetic metric fallbacks, premature campaign completion, approval replay attacks, Director concurrency, atomic state persistence, and encapsulation.
- **Decision**:
  - Enforced registered dataset ID lookup (`DS_\d{6}`) via `DatasetService.list_datasets()` in `CampaignDispatcherBridge`, preventing raw symbol strings (`EURUSD`) from being passed as `dataset_id`.
  - Removed all synthetic metric fallbacks (`1.5` / `0.85`) across research execution engine and completion callbacks; missing metrics default strictly to `0.0` (UNAVAILABLE).
  - Enforced campaign status `COMPLETED` ONLY when `completed_experiments >= total_experiments`.
  - Secured `HumanApprovalGate` against replay attacks with single-use token tracking in `CampaignDispatcherBridge`.
  - Fixed Director FSM concurrency in multi-campaign environments to prevent state corruption.
  - Implemented `.tmp` file write + atomic `os.replace` for state persistence in `RehydrationSupervisor`.
  - Added thread-safe `update_campaign` method to `ResearchExecutionEngine`.
- **Impact**: Restores institutional-grade scientific integrity, security, and fault tolerance across the ATHENA v3 autonomous research loop. All 332 tests pass.

---

### [2026-09-06] DL-0015: Metric Integrity & Availability Semantics (ENG-16)

- **Context**: A post-hardening audit of metric semantics revealed that initializing uncalculated/failed metrics to `0.0` conflated genuinely calculated zero metrics (`Sharpe = 0.0`) with unavailable/uncalculated metrics (`Sharpe = None`).
- **Decision**:
  - **Why**: Scientific integrity requires that unavailable/uncalculated metrics are never confused with calculated zero performance.
  - **Alternatives**:
    1. Special sentinel float values like `-999.0` (Rejected: error-prone, pollutes calculations).
    2. String representation `"UNAVAILABLE"` in domain models (Rejected: breaks numeric typing).
    3. `float | None` semantics (Selected: standard Python/Pydantic optional typing).
  - **Trade-offs**: Callers must explicitly check for `None` before performing arithmetic aggregations.
  - **Changes**: Updated `Campaign` and `CampaignSummary` models, `ResearchExecutionEngine`, `ResearchCompletionCallbackHandler`, `EvidenceRetriever`, and REST API endpoints to preserve `float | None` semantics.
- **Impact**: Guarantees zero false evidence creation or metric conflation. All 345 tests pass.

---

### [2026-09-06] DL-0016: Interactive Knowledge Graph Visualizer Architecture & Contract Alignment (ENG-17)

- **Context**: ATHENA Task 20 Phase 2 requires an interactive Knowledge Graph Visualizer (`graph.js`) to visually explore research findings, experiment results, strategy hypothesis tests, feature importance, market regimes, research campaigns, and hypothesis contradictions without adding heavy JS dependencies.
- **Decision**:
  - **Why**: Pure SVG + Vanilla JS guarantees zero external npm dependency overhead, 100% deterministic client rendering, and zero build tool chain complexity.
  - **Alternatives**:
    1. D3.js / Cytoscape.js (Rejected: introduces heavy external JS libraries, breaks zero-dep UI invariant).
    2. React Flow (Rejected: requires React framework rewrite).
    3. Pure SVG + Vanilla JS (Selected: lightweight, fast, self-contained).
  - **Trade-offs**: Requires custom multi-tier radial positioning math and SVG zoom/pan event handlers.
  - **Contract Alignment**: Map backend `node_id`, `node_type`, `attributes` directly in `graph.js` while supporting `UNAVAILABLE` fallback strings for missing metrics.
- **Impact**: Delivers complete interactive Knowledge Graph Visualizer with zero foreign dependencies, full contradiction mode, Node Inspector, search/filter controls, and 343/343 passing pytest suite.

---

### [2026-09-06] DL-0017: Optional LLM Scientist Provider Abstraction & Grounding Architecture (ENG-18)

- **Context**: ATHENA Task 21 Phase 1 requires an architecture audit to determine how an optional Large Language Model (LLM) reasoning layer can be integrated into the AI Scientist subsystem (`src/athena/scientist/`) without compromising ATHENA's empirical research integrity, reproducibility, or human approval controls.
- **Decision**:
  - **Why**: Empirical data, backtest metrics (Sharpe, DSR, PSR, Drawdown), and dataset SHA-256 hashes must remain the absolute source of truth. LLM outputs are an optional reasoning layer and must never become empirical evidence.
  - **Architecture**: Defined `AbstractLLMProvider` interface, bounded `EvidenceBundle` prompt context, `CitationValidator` post-LLM verification gate, and `DeterministicFallbackProvider` to guarantee 100% system availability when LLMs are offline or unconfigured.
  - **Human Approval Boundary**: All LLM-generated proposals convert to standard `ExperimentProposal` objects and pass through `HumanApprovalGate` before campaign execution. Zero direct execution.
- **Impact**: Establishes formal blueprint for optional LLM scientist integration while guaranteeing 100% empirical research integrity and zero mandatory cloud LLM dependency.

---

### [2026-09-06] DL-0018: Optional LLM Scientist Provider Interface & Contract Foundation (ENG-19 / Task 21.1)

- **Context**: ATHENA Task 21.1 requires introducing a provider-neutral abstraction layer (`AbstractLLMProvider`, `LLMProviderRequest`, `LLMProviderResponse`, `LLMErrorCategory`, `LLMOperationalMetadata`) without implementing real provider adapters (OpenAI, Anthropic, Ollama) or introducing foreign LLM SDK dependencies.
- **Decision**:
  - **Why**: Decouples the AI Scientist reasoning engine (`src/athena/scientist/`) from specific LLM provider APIs and vendor SDKs. Allows local (Ollama) and cloud (OpenAI/Anthropic) providers to be added seamlessly in future sub-tasks without altering reasoning engines or empirical models.
  - **Telemetry Isolation**: Strictly separates operational LLM telemetry (`latency_seconds`, `input_tokens`, `output_tokens`, `total_tokens`, `cost_estimate_usd`) in `LLMOperationalMetadata` from empirical backtest metrics (`sharpe_ratio`, `deflated_sharpe_ratio`, `max_drawdown`).
  - **Error Visibility**: Explicitly types 9 error categories (`SUCCESS`, `UNAVAILABLE`, `TIMEOUT`, `RATE_LIMITED`, `AUTHENTICATION_ERROR`, `NETWORK_ERROR`, `INVALID_RESPONSE`, `PROVIDER_ERROR`, `UNKNOWN_ERROR`) in `LLMErrorCategory` so fallback mechanisms can handle failures gracefully without unhandled exceptions.
  - **Zero Foreign Dependencies**: Implemented using pure Python stdlib + `pydantic`. Zero third-party LLM SDKs added.
- **Impact**: Establishes clean, type-safe foundation for optional LLM reasoning with 355/355 passing unit tests and 0 mypy strict errors across 180 source files.

---

### [2026-09-07] DL-0019: Evidence Grounding & EvidenceBundle Serialization Engine (ENG-20 / Task 21.2)

- **Context**: ATHENA Task 21.2 requires establishing a strict grounding boundary between ATHENA's authoritative research data and future LLM providers via a bounded, immutable `EvidenceBundle` and deterministic `EvidenceBundleBuilder`.
- **Decision**:
  - **Why**: Protects system safety and scientific integrity by denying LLMs arbitrary database, filesystem, or repository access. The LLM receives exclusively an explicitly constructed, bounded `EvidenceBundle` payload.
  - **Metric Integrity**: Strict `float | None` metric preservation. Calculated `0.0` remains `0.0`, while missing or unavailable metrics remain `None` (`null` in JSON). Missing metrics are never converted or interpolated into fake zeros.
  - **Bounding & Truncation**: Enforces configurable limits on findings, experiments, contradictions, strategies, features, and max serialized JSON byte size (`max_serialized_bytes`). Truncation is explicitly reported in `BundleBoundsMetadata` with exact omitted counts and reasons.
  - **Citation IDs & Provenance**: Assigns bundle-local citation IDs (`CIT-FND-...`, `CIT-EXP-...`, `CIT-CTR-...`, `CIT-DS-...`, `CIT-STRAT-...`, `CIT-FEAT-...`) and records dataset SHA-256 fingerprints, experiment config hashes, and repository git commit hash.
  - **Registry Verification**: Validates strategy and feature names against `STRATEGY_REGISTRY` and `FEATURE_TRANSFORMER_REGISTRY`, flagging unregistered components (`is_registered=False`).
- **Impact**: Delivers complete, deterministic, grounded context serialization engine with 363/363 passing unit tests and 0 mypy strict errors across 183 source files.

---

### [2026-09-07] DL-0020: Structured Scientist LLM Response Contract Architecture (ENG-21 / Task 21.3)

- **Context**: ATHENA Task 21.3 requires defining the exact typed output contract (`ScientistLLMResponse`) returned by LLM provider adapters to prevent unvalidated LLM prose from becoming empirical research truth.
- **Decision**:
  - **Why**: LLM outputs are reasoning hypotheses, not empirical evidence. Structured schema enforcement guarantees that all claims, metric assertions, citations, and proposed experiments are explicitly typed for downstream validation before any potential human approval or experiment campaign execution.
  - **Claim & Citation Structure**: Defines `ScientistClaim` (`OBSERVATION`, `INTERPRETATION`, `HYPOTHESIS`, `RECOMMENDATION`) and `MetricClaim` with explicit machine-readable `citation_ids`. Requires explicit separation of `supporting_citation_ids` and `contradicting_citation_ids`.
  - **Uncertainty Isolation**: Models qualitative LLM uncertainty in `ModelUncertainty` (`LOW`, `MEDIUM`, `HIGH`, `UNCERTAIN`), strictly preventing model self-assessed confidence from masquerading as empirical statistical confidence (e.g. DSR $p$-values).
  - **Proposal Separation**: `ProposedLLMExperiment` is structured as a reasoning proposal. It contains zero execution capability and must pass `CitationValidator` (Task 21.4) and `HumanApprovalGate` before campaign creation.
  - **Provider Neutrality & Strict Validation**: Built with pure Pydantic v2 `frozen=True` and stdlib primitives. Includes `schema_version = "1.0.0"` validation and `ScientistResponseStatus` failure handling.
- **Impact**: Establishes robust, zero-hallucination structured response contract with 372/372 passing unit tests and 0 mypy strict errors across 184 source files.

---

### [2026-09-07] DL-0021: Deterministic Citation Validation & Claim Verification Gate (ENG-22 / Task 21.4)

- **Context**: ATHENA Task 21.4 requires building a 100% deterministic, offline validation gate (`CitationValidator`) that evaluates structured `ScientistLLMResponse` payloads against the authoritative `EvidenceBundle` to prevent hallucinated citations, metric value fabrication, or invalid strategy/feature references from reaching human review.
- **Decision**:
  - **Why**: The LLM must NEVER become the source of truth for research findings or metric values. ATHENA's empirical data is strictly authoritative. Any claim or proposal generated by an LLM must be verified against the grounded bundle before acceptance.
  - **9-Step Deterministic Gate**: Implemented `CitationValidator.validate()` executing sequential verification:
    1. Status assertion (`VALID` vs `INSUFFICIENT_EVIDENCE`)
    2. `bundle_id` matching
    3. Citation existence verification against all bundle citation IDs
    4. Registered strategy and feature validation (`STRATEGY_REGISTRY`, `FEATURE_TRANSFORMER_REGISTRY`)
    5. Metric claim value matching against authoritative bundle metrics with strict `float | None` preservation (fabricating `0.0` for `None` metric explicitly fails validation)
    6. Claim citation grounding and verification status assignment (`VERIFIED`, `UNSUPPORTED`, `CONTRADICTED`)
    7. Proposed experiment validation (target strategy, target features, citation references)
    8. Contradiction integrity check (verifying if contradicting citations in bundle were cited or acknowledged)
    9. Status determination (`VALID`, `PARTIAL`, `INVALID`) and comprehensive error/warning logging.
  - **Zero Network / Zero External Dependencies**: Runs 100% offline using pure stdlib + Pydantic. Zero network requests, zero LLM SDKs, zero API keys required.
  - **Immutability & Determinism**: Returns an immutable `CitationValidationResult` with byte-identical JSON serialization across repeated invocations over identical inputs.
- **Impact**: Establishes fail-closed scientific verification gate with 391/391 passing unit tests and 0 mypy strict errors across 186 source files.

---

### [2026-09-07] DL-0022: Deterministic Scientist Fallback Engine Architecture (ENG-23 / Task 21.5)

- **Context**: ATHENA Task 21.5 requires building a 100% deterministic, zero-LLM fallback engine (`DeterministicScientist`) that produces structured `ScientistLLMResponse` outputs from `EvidenceBundle` context when LLM providers are offline, unavailable, unconfigured, or failing validation.
- **Decision**:
  - **Why**: ATHENA must remain fully functional as an evidence-grounded research assistant even in offline environments or when external LLM providers fail.
  - **Zero Fabrication Invariant**: All claims and metrics are derived strictly from `EvidenceBundle`. The fallback NEVER manufactures metrics (Sharpe, DSR, drawdown, win rates), sample sizes, or dataset facts.
  - **Strict Metric Semantics**: Preserves `0.0` (calculated zero) vs `None` (unavailable metric). `None` is NEVER converted to `0.0`.
  - **Deterministic Ranking & Tie Handling**: Enforces explicit sorting rules (metric value descending, `experiment_id` ascending). Tied metrics are reported explicitly, citing all tied evidence.
  - **Mandatory Validator Integration**: Every generated response passes through `CitationValidator.validate(bundle, response)`.
  - **Zero Provider Dependencies**: Built with pure stdlib + Pydantic v2. Zero network calls, zero LLM SDKs, zero vendor coupling.
- **Impact**: Delivers complete, provider-independent research reasoning fallback engine with 403/403 passing unit tests and 0 mypy strict errors across 188 source files.

---

### [2026-09-07] DL-0023: NVIDIA LLM Provider Integration Architecture (ENG-24 / Task 21.6)

- **Context**: ATHENA Task 21.6 requires implementing `NVIDIAProvider` in `src/athena/scientist/llm/nvidia.py` extending `AbstractLLMProvider` to connect ATHENA's vendor-neutral LLM provider contract to NVIDIA's hosted NIM chat completions API (`https://integrate.api.nvidia.com/v1/chat/completions`).
- **Decision**:
  - **Why**: Connects ATHENA to high-performance hosted NIM endpoints (default model `"nvidia/nemotron-3.5-lightning-30b-a3b"`) using vendor-neutral abstractions without leaking provider-specific implementation details into `ScientistReasoningEngine` or introducing third-party SDK dependencies.
  - **Zero Foreign Vendor SDKs**: Implemented strictly with standard Python HTTP primitives (`urllib.request`, `json`, `time`). Zero third-party SDKs (`openai`, `anthropic`, `nvidia`) introduced into project dependencies.
  - **Process-Local Secret Safety**: Reads `NVIDIA_API_KEY` strictly from environment variables. Authorization headers (`Bearer ...`) are strictly isolated and NEVER logged, printed, output in exception tracebacks, or included in `LLMOperationalMetadata`. Missing API key gracefully returns `LLMErrorCategory.AUTHENTICATION_ERROR` without throwing exceptions or crashing.
  - **9 HTTP Status Code Mappings**: Maps standard HTTP status codes and socket exceptions to `LLMErrorCategory`:
    - `401`, `403` -> `AUTHENTICATION_ERROR`
    - `429` -> `RATE_LIMITED`
    - `TimeoutError` / socket timeout -> `TIMEOUT`
    - `URLError` / socket connection error -> `NETWORK_ERROR`
    - `500`, `502`, `503` -> `PROVIDER_ERROR`
    - Bad JSON or missing fields -> `INVALID_RESPONSE`
  - **Operational Telemetry Isolation**: Measures wall-clock execution latency (`latency_seconds`), captures usage tokens (`input_tokens`, `output_tokens`, `total_tokens`), and extracts `raw_response_id`. Leaves `cost_estimate_usd = None` (preventing fabricated cost figures).
  - **Response Cleaning & Fence Handling**: Strips outer markdown code fences (```json ... ``` or ```markdown ... ```) prior to JSON parsing to handle raw LLM formatting variants cleanly.
  - **Offline-Default Testing**: The standard `pytest` suite runs 100% offline using `urllib.request.urlopen` monkeypatch mocks (`tests/unit/test_nvidia_provider.py`). Opt-in live testing (`tests/integration/test_nvidia_live.py`) is decorated with `@pytest.mark.live_nvidia` and guarded by `NVIDIA_API_KEY` environment presence.
- **Impact**: Establishes robust NVIDIA NIM LLM provider integration with 414/414 passing unit tests, 1 skipped (live test), and 0 mypy strict errors across 189 source files.

---

### [2026-09-07] DL-0024: Scientist → Structured Experiment Proposal Bridge Architecture (ENG-25 / Task 21.7.1)

- **Context**: ATHENA Task 21.7.1 requires implementing `ScientistProposalBuilder` in `src/athena/scientist/proposal/builder.py` to convert a validated `ScientistLLMResponse` and its grounded `EvidenceBundle` into a strongly typed `ValidatedResearchProposal` for human approval workflows (`HumanApprovalGate`).
- **Decision**:
  - **Why**: Enforces a strict human-in-the-loop security boundary. The Scientist module must NEVER directly modify campaign state, dispatch research campaigns, or execute automated strategy backtests. All proposed experiments must pass through deterministic validation gates before reaching human review.
  - **Fail-Closed Validation Gates**:
    1. Response status must be strictly `VALID` (`ScientistResponseStatus.VALID`). Non-valid statuses (`INVALID`, `INSUFFICIENT_EVIDENCE`, `REFUSED`, `UNPARSABLE`) are immediately rejected (`REJECTED_INVALID_RESPONSE`).
    2. `bundle_id` alignment: `ScientistLLMResponse.bundle_id` must match `EvidenceBundle.bundle_id` (`REJECTED_CITATION_VALIDATION_FAILED`).
    3. Proposed experiment presence: Response must contain a non-null `proposed_experiment` (`REJECTED_NO_PROPOSED_EXPERIMENT`).
    4. Registry membership validation: Target strategy must exist in `STRATEGY_REGISTRY` (`REJECTED_INVALID_STRATEGY`) and target features must exist in `FEATURE_TRANSFORMER_REGISTRY` (`REJECTED_INVALID_FEATURE`).
    5. Parameters dictionary check: `suggested_parameters` must be a valid `dict` payload (`REJECTED_MALFORMED_PARAMETERS`).
    6. Citation Validator gate: Must pass `CitationValidator.validate()` without invalid status or citation errors (`REJECTED_CITATION_VALIDATION_FAILED`).
    7. Dataset resolution via `DatasetService`: Symbol and timeframe must strictly resolve to exactly 1 registered dataset in `DatasetService`. Unregistered symbols/timeframes (0 matches) or ambiguous queries (>1 matches) produce `REJECTED_DATASET_UNRESOLVED`. Synthetic default fallback to `DS_000001` or arbitrary guessing is strictly forbidden.
  - **Zero Fabricated Metrics**: Preserves `float | None` semantics for metrics (`sharpe_ratio`, `max_drawdown`, `win_rate`, `profit_factor`). `None` indicates unavailable metric data, while `0.0` represents an empirically calculated zero.
  - **Deterministic Proposal ID Hashing**: Generates canonical `proposal_id` via SHA-256 digest (`PROP_<hash[:12]>`) computed over `bundle_id`, `target_strategy`, `target_symbol`, `target_timeframe`, sorted target features, and sorted parameter keys.
  - **Human Approval Boundary**: Wraps payload into `ValidatedResearchProposal` containing target strategy, target features, resolved dataset ID, parameters, risk tier, citation IDs, and rationale. Output is ready for `HumanApprovalGate` consumption.
- **Impact**: Establishes fail-closed proposal bridge with 434/434 passing unit tests and 0 mypy strict errors across 192 source files.

---

### [2026-09-07] DL-0025: Validated Research Proposal → Human Approval Integration Architecture (ENG-26 / Task 21.7.2)

- **Context**: ATHENA Task 21.7.2 requires integrating `ValidatedResearchProposal` (from Task 21.7.1) into `HumanApprovalGate` (`src/athena/director/approval/`) WITHOUT allowing the AI Scientist to execute research, dispatch campaigns, mutate campaign state, or bypass human authorization.
- **Decision**:
  - **Why**: Enforces a non-negotiable security boundary where ONLY explicit human action can transition a proposal request from `PENDING` to `APPROVED`. Neither LLM reasoning outputs, Scientist recommendations, `CitationValidator` passes, nor `ScientistProposalBuilder` successes can automatically authorize research execution.
  - **Strongly Typed Models & State Machine**: Implemented `ApprovalStatus` (`PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, `CANCELLED`) and `ProposalApprovalRequest` frozen BaseModel (`src/athena/director/approval/models.py`). Preserves full provenance (`proposal_id`, `bundle_id`, `response_id`, `resolved_dataset_id`, `supporting_citation_ids`, created/decision timestamps, approver identity, rejection/cancellation reasons).
  - **Idempotency & Proposal Identity**: Submitting an identical `ValidatedResearchProposal` (identified by canonical SHA-256 digest `PROP_<hash[:12]>`) returns the existing request without creating duplicate pending approvals.
  - **Fail-Closed Type Safety**: `submit_proposal_for_approval()` strictly requires a `ValidatedResearchProposal` instance. Raw LLM responses, unvalidated objects, or malformed dicts are rejected fail-closed.
  - **Terminal State Immutability**: Terminal states (`APPROVED`, `REJECTED`, `EXPIRED`, `CANCELLED`) cannot be re-approved, changed, or reopened.
  - **Campaign & Execution Isolation**: Calling `approve_proposal()` changes approval status to `APPROVED` but strictly refrains from dispatching campaigns, invoking `CampaignEngine`/`ResearchExecutionEngine`, or mutating `Director` FSM state.
  - **REST API Extensions**: Added proposal approval endpoints (`/api/v1/director/proposals/pending`, `/approve`, `/reject`, `/cancel`) to `src/athena/workspace/server/routes/director.py`.
- **Impact**: Establishes robust proposal human approval integration with 453/453 passing tests (1 skipped), 0 mypy strict errors across 194 source files, and 0 ruff linter violations.

---

### [2026-09-07] DL-0026: Approved Proposal → Campaign Dispatch Bridge Architecture (ENG-28 / Task 21.7.3)

- **Context**: ATHENA Task 21.7.3 requires implementing a deterministic, fail-closed bridge connecting an `APPROVED` `ValidatedResearchProposal` and its corresponding `ProposalApprovalRequest` to quantitative research `Campaign` creation and dispatching in `ResearchExecutionEngine`.
- **Decision**:
  - **Why**: Human approval sign-off authorizes the **exact** proposal content. The dispatch bridge must guarantee that approved proposal content is immutable, that non-approved proposal requests (e.g. `PENDING`, `REJECTED`, `CANCELLED`, `EXPIRED`) cannot dispatch, and that attempts to dispatch mutated proposal payloads fail closed immediately.
  - **Fine-Grained Domain Exception Hierarchy**: Defined explicit domain exception subclasses derived from `DispatcherBridgeError`:
    - `ApprovalNotFoundError`: Request ID or proposal ID not found.
    - `ProposalNotApprovedError`: Proposal request is not in `APPROVED` status.
    - `ProposalMismatchError`: Proposal structural IDs (`proposal_id`, `bundle_id`, `response_id`, `resolved_dataset_id`) do not align with request.
    - `ProposalMutationError`: Input proposal object differs from approved proposal snapshot.
    - `DatasetUnavailableError`: Target dataset is missing from `DatasetService` or symbol/timeframe mismatches.
    - `StrategyUnavailableError`: Target strategy is missing from `STRATEGY_REGISTRY`.
    - `FeatureUnavailableError`: Target feature transformer is missing from `FEATURE_TRANSFORMER_REGISTRY`.
    - `InvalidProposalParametersError`: Parameter payload is malformed or invalid.
  - **Exact Proposal Immutability & Content Verification**: `dispatch_approved_proposal()` retrieves the frozen `ValidatedResearchProposal` snapshot stored in `ProposalApprovalRequest.proposal`. If an explicit proposal object is provided during dispatch, it is verified field-for-field against the approved snapshot. Any mutation (parameters, strategy, features, dataset, symbol, timeframe, experiment count, or title) triggers `ProposalMutationError`.
  - **Zero Fallback & Zero Parameter Fabrication**:
    - **Dataset**: Must exist in `DatasetService` matching exact symbol and timeframe. Zero fallback to `DS_000001` or arbitrary datasets.
    - **Strategy**: Must exist in `STRATEGY_REGISTRY`. Zero substitution of `MeanReversionStrategy` or default strategies.
    - **Features**: All features must exist in `FEATURE_TRANSFORMER_REGISTRY`.
    - **Parameters**: Preserves exact suggested parameter dict without adding default substitutions or fabricating values.
  - **Restart-Resilient Idempotency & Thread Safety**: Enforces single-use dispatch via thread-safe `threading.RLock()` synchronization, in-memory `_dispatched_proposals` cache, and restart-resilient campaign lookup (`execution_engine.list_campaigns()`). Repeated dispatch calls return the exact existing `Campaign` without creating duplicates.
  - **Campaign Lineage & Provenance**: Created `Campaign` includes `proposal_id` and `approval_request_id` fields, categorical tags (`"autonomous"`, `"proposal"`, strategy, symbol), and audit notes (`PROP_ID:...`).
  - **REST API Route**: Added `POST /api/v1/director/proposals/dispatch` to `src/athena/workspace/server/routes/director.py`.
- **Impact**: Establishes fail-closed proposal dispatch bridge with 28 new test cases (`tests/unit/test_proposal_campaign_dispatch.py`), complete Phase 18 end-to-end scientific integrity verification, and 0 mypy strict errors across 194 source files.

---

### [2026-09-07] DL-0010: Native Windows Production Process & Service Strategy (DEPLOY-02.3)

- **Context**: ATHENA requires a production process/service management strategy on Windows 10 Pro targeting `127.0.0.1:8000` without installing 3rd-party service wrappers (e.g. NSSM) or running ephemeral containers.
- **Decision**:
  - Implemented native PowerShell startup & control scripts in `D:\Athena\scripts/`:
    - `start_athena.ps1`: Starts Uvicorn server using Python 3.12 (`D:\Athena\.venv312`) bound strictly to loopback interface `127.0.0.1:8000`, logging outputs to `D:\Athena\logs\athena_server.log` on D: drive.
    - `stop_athena.ps1`: Gracefully terminates server process on port 8000.
    - `register_athena_task.ps1`: Registers native Windows Scheduled Task `ATHENA_Workspace_Server` for automatic logon startup and 3-retry auto-restart on failure.
  - Documented native Windows strategy in `docs/DEPLOYMENT.md`.
- **Impact**: Guarantees zero third-party service dependencies, loopback-only network isolation, and D: drive storage persistence for logs and workspace artifacts.

---

### [2026-09-08] DL-0011: Local D: Drive Backup & Recovery Architecture (DEPLOY-02.4)

- **Context**: Prior to private host remote deployment, ATHENA requires a verifiable local backup and disaster recovery architecture to protect authoritative research state (`datasets/` and `artifacts/`).
- **Decision**:
  1. **Selected Layered Backup Strategy (Option D)**: Implemented primary automated local snapshots under `D:\Athena_Backups\` via `scripts/backup_athena.ps1` and `scripts/restore_athena.ps1`, preserving physical drive isolation from the repository root.
  2. **Alternatives Evaluated**: Evaluated direct cloud upload (rejected due to network egress & secret isolation risks), third-party backup software (rejected to maintain zero external software dependencies), and external USB mirroring (recommended as secondary operational replication layer).
  3. **Atomic 2-Phase Staging & Finalization**: Created backups under `.staging/` first, generated SHA256 manifests, validated staging archives, and atomically renamed completed staging directories to `snapshots/<backup-id>/`.
  4. **Strict Byte-Preservation for Scientific Provenance**: Raw market datasets, dataset registries, experiment records, campaign ledgers (`ledger.jsonl`), and evidence bundles are archived without parsing, re-encoding, or transformation, preserving original SHA256 provenance contracts.
  5. **Strict Secret & Cache Exclusion**: Excluded `.env`, `.env.*`, `*.key`, `*.pem`, `NVIDIA_API_KEY`, `.venv312`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, and runtime logs from backup archives.
  6. **Physical Drive Failure Acknowledgement**: Documented explicitly in `docs/BACKUP_RECOVERY.md` that local backups on `D:\` do not protect against physical D: drive hardware failure, requiring offsite secondary replication.
- **Impact**: Establishes verifiable local backup & restore tooling with 4 new unit tests (`tests/unit/test_backup_restore.py`), 0 mypy errors across 195 source files, clean ruff lint, and 5/5 GREEN CI.

---

### [2026-09-08] DL-0012: Private Cloudflare Zero Trust & WARP Remote Access Architecture (DEPLOY-02.5)

- **Context**: ATHENA requires secure, encrypted remote access to the workspace UI and REST API for authorized single-user research management (`wdsadhunik@gmail.com`) without purchasing a custom domain, opening public firewall ports, exposing port 8000 to the public internet or local physical LAN, or modifying Python scientific backend code.
- **Decision**:
  - **Selected Architecture (Candidate D)**: Implemented Private Network Tunneling via Cloudflare Zero Trust, `cloudflared` Windows daemon, and Cloudflare WARP Client routing.
  - **Why**: Zero domain cost ($0.00), zero public IP ports, zero public DNS records, full support for WebSockets, large Parquet file downloads, and long-running campaign backtests without Cloudflare Worker 50MB caps or 30ms CPU limits.
  - **Alternatives Considered**:
    1. *Cloudflare Workers Backend Proxy (Candidates A/B)*: Rejected due to inability to compile C-extensions (`numpy`, `pandas`, `pyarrow`), 50MB response caps, and subrequest timeouts.
    2. *Named Tunnel Public Hostname (Candidate C)*: Rejected because Named Tunnels require a custom domain on Cloudflare DNS.
    3. *Router Port Forwarding / Public IP*: Rejected due to high vulnerability exposure and lack of Zero Trust identity perimeter.
  - **Trade-offs**: Remote devices must install and connect the free Cloudflare WARP client authenticated as `wdsadhunik@gmail.com` to reach `http://athena.internal:8000`.
  - **Credentials Governance**: Configuration (`config.yml`) and tunnel credentials reside strictly in `C:\ProgramData\cloudflared\` outside git tracking and local ATHENA backups (`D:\Athena_Backups`).
- **Impact**: Establishes zero-domain, zero-inbound-port private remote access architecture for ATHENA with 100% loopback-only binding on `127.0.0.1:8000`.

---

### [2026-09-09] DL-0018: R001 Phase 4 H5 Engine & Trading-Day Block BCa Bootstrap Infrastructure

- **Context**: ATHENA Research Program R001 Phase 4 requires implementing Hypothesis H5 (Post-Breakout Efficiency Ratio / PBER Engine) and Trading-Day Block $BC_a$ (Bias-Corrected and Accelerated) Bootstrap Infrastructure for non-parametric statistical confidence interval estimation.
- **Decision**:
  - **H5 PBER Metric Definition**: PBER is defined as $\text{PBER} = \frac{\text{Distance Cleared Beyond Breakout Side Level}}{\text{Asian Range Width}}$. Asian range width must be strictly positive ($\text{Range} > 0.0$); zero-range sessions return `breakout_occurred = False`.
  - **1 Breakout Event Per Session Rule**: Only the *first* valid bar breach of the Asian range defines the breakout event (`breakout_side`, `breakout_price`, `breakout_timestamp`). Subsequent breaches within the same session are ignored.
  - **Double-Breach Rule**: If a single bar breaches both Asian High and Asian Low, the side with the larger price distance beyond the boundary is selected. If distances are equal, the bar is excluded as ambiguous.
  - **Asian Session Firewall**: Asian session bars (00:00–08:00 UTC) CANNOT break the Asian reference range. `compute_session_pber` enforces `breakout_occurred = False` for all Asian sessions by structural invariant.
  - **Late-London Horizon Censoring**: London breakouts occurring at or after 15:00 UTC with a 2-hour evaluation window extending past 16:00 UTC are censored at 16:00 UTC if a New York breakout occurs on or after 16:00 UTC, setting `is_censored = True`.
  - **Day-Paired Wilcoxon Signed-Rank Primary Engine**: H5 omnibus statistical test uses `paired_wilcoxon_test` across paired trading days ($D_i$) where BOTH London and New York sessions exhibit valid Asian range breakouts. Rank-biserial correlation $r_{\text{rb}}$ measures effect size. Secondary unpaired Mann-Whitney U test reports across all qualifying London and NY breakouts.
  - **True $BC_a$ Bootstrap Infrastructure**: Implemented `TradingDayBlockBootstrap` performing block-preserving bootstrap resampling across trading-day blocks ($D_i$). Calculates exact bias-correction factor $z_0 = \Phi^{-1}\left(\frac{\#\{\hat{\theta}^b < \hat{\theta}\}}{B}\right)$ and jackknife acceleration factor $a = \frac{\sum_i (\bar{\theta} - \theta_{(i)})^3}{6 \left[\sum_i (\bar{\theta} - \theta_{(i)})^2\right]^{3/2}}$.
  - **Zero-Variance Degenerate Firewall**: If jackknife variance is zero ($\sum_i (\bar{\theta} - \theta_{(i)})^2 == 0$), $BC_a$ acceleration $a$ is undefined. `TradingDayBlockBootstrap` sets `status = "DEGENERATE"` and `ci_lower = None, ci_upper = None`. Silent fallback to unadjusted percentile bootstrap is strictly forbidden.
- **Impact**: Establishes complete Phase 4 statistical engine and $BC_a$ bootstrap infrastructure with 76/76 passing research unit tests, 557/557 passing repository-wide tests, 0 mypy strict errors across 202 source files, and 0 ruff linter violations.

---

### [2026-09-09] DL-0019: R001 Phase 4 H5 Scientific Semantics Hardening (Audit Corrections)

- **Context**: A scientific correction audit of Phase 4 identified two implementation details requiring strict hardening against the frozen specification (`R001_MARKET_SESSION_STRUCTURE.md`):
  1. *Double-Breach Rule Alignment*: The initial implementation checked close price direction before excursion distance, violating Approach B (excursion distance cleared beyond Asian High vs Low).
  2. *PBER 2-Hour Post-Breakout Window Semantics*: When `session_bars` were missing, `compute_session_pber` fell back to full 8-hour session High/Low prices, breaching the 2-hour post-breakout observation window contract.
- **Decision**:
  - **Approach B Double Breach Enforcement**: Modified `compute_session_pber` in `src/athena/research/r001/hypotheses.py` so that ANY bar breaching both Asian High ($H_{\text{Asian}}$) and Low ($L_{\text{Asian}}$) evaluates $d_{\text{high}} = H_{\text{bar}} - H_{\text{Asian}}$ versus $d_{\text{low}} = L_{\text{Asian}} - L_{\text{bar}}$ FIRST. If $d_{\text{high}} > d_{\text{low}}$, breakout direction is `UPSIDE`; if $d_{\text{low}} > d_{\text{high}}$, breakout direction is `DOWNSIDE`; if equal, the bar is excluded as ambiguous (`continue`).
  - **Strict Post-Breakout Window Availability**: Removed full 8-hour session High/Low fallback when `session_bars` is missing or empty. `compute_session_pber` now strictly sets `is_unavailable = True`, `pber = None`, `mfe = None`, `mae = None` whenever intraday bar data is unavailable to evaluate the post-breakout window.
  - **Target BCa Parameter Clarification**: Confirmed and documented that 95% $BC_a$ confidence intervals apply to **mean $\Delta \text{PBER}$** ($\mathbb{E}[\Delta \text{PBER}]$), while effect size for the paired Wilcoxon test is reported as rank-biserial correlation $r_{\text{rb}}$.
  - **Unclipped PBER Mathematical Domain**: Confirmed that PBER is mathematically defined as an unclipped ratio in $[0, \infty)$ measuring expansion relative to Asian range width, with zero artificial clipping to $[0, 1]$.
- **Impact**: Hardens $H_5$ scientific semantics with 78 passing research unit tests, 572 passing repository-wide unit tests, 0 mypy strict errors across 202 source files, and 0 ruff linter violations.

---

### [2026-09-09] DL-0020: R001 Phase 5 Program Orchestrator & Markdown Report Generator Architecture

- **Context**: ATHENA Research Program R001 Phase 5 requires implementing the Program Orchestrator (`R001DatasetRunner`, `R001StudyAggregator`), structured Pydantic result models (`R001DatasetResult`, `R001GlobalFamilyAResult`, `R001StudyResult`), deterministic 4-layer Markdown report generator (`R001ReportGenerator`), and a controlled synthetic in-memory fixture test suite.
- **Decision**:
  - **Single-Dataset Execution (`R001DatasetRunner`)**: Executes $H_1..H_5$ hypothesis engines on a single dataset, calculates $BC_a$ bootstrap confidence intervals for each hypothesis, and performs local per-dataset 5-hypothesis Holm-Bonferroni FWER adjustment (`local_family_a`).
  - **2-Tier Global Family A FWER Step-Down (`R001StudyAggregator`)**: Aggregates per-dataset results across all 14 datasets ($14 \times 5 = 70$ primary hypothesis tests). Performs a global 70-unit Holm-Bonferroni step-down adjustment at $\alpha_{\text{family}} = 0.01$ to control Familywise Error Rate across the full research study, storing updated global adjusted p-values and significance flags in `R001GlobalFamilyAResult`.
  - **4-Layer Report Generator (`R001ReportGenerator`)**: Formats `R001StudyResult` into a 4-layer structured Markdown report (Layer 1: Empirical Observations, Layer 2: Primary Hypothesis Results, Layer 3: Controlled Validation Results, Layer 4: Global Confirmatory FWER & Synthesis).
  - **Mandatory Scientific Claim Firewall Disclaimer**: Appends an unalterable Scientific Claim Firewall disclaimer block at the end of every generated report explicitly stating: (1) NOT TRADING ADVICE / NO STRATEGY INFERENCE, (2) NO PARAMETER OPTIMIZATION, and (3) NO REAL-CORPUS INFERENTIAL CONFIRMATION.
  - **Bitwise Determinism**: Supported `override_timestamp` parameter in `generate_markdown_report()` and `to_deterministic_dict()` in `R001StudyResult` for bitwise reproducible object comparison and test assertion.
  - **Strict Inferential Boundary**: Operated 100% on controlled synthetic in-memory fixtures. `REAL-CORPUS INFERENCE = 0`.
- **Impact**: Establishes complete Phase 5 program orchestrator and report generator infrastructure with 83/83 passing research unit tests, 577/577 passing repository-wide unit tests, 0 mypy strict errors across 204 source files, and 0 ruff linter violations.

---

### [2026-09-14] DL-0030: Formal Ratification of ATHENA R002 Methodology (D-R002-01 to D-R002-14) and Implementation of Phases 1 & 2

- **Context**: Following the successful scientific closure and archiving of Research Program R001 (`r001-empirical-complete`), the ATHENA research program commenced R002: *Intraday Session Volatility Hierarchy, Directional Pairwise Contrasts, and Scale Invariance Across Asset Classes*. A rigorous methodology dossier (`docs/research/R002_METHODOLOGY_DOSSIER.md`) was constructed and subjected to pre-ratification forensic auditing. The human reviewer formally ratified Decisions D-R002-01 through D-R002-14, authorizing Phase 1 (Architecture & Testing) and Phase 2 (Synthetic Validation). Real empirical execution remains strictly unauthorized.
- **Ratified Methodology Decisions**:
  1. **D-R002-01 (Research Question Framing)**: Pre-specified directional research question testing London > Asian and NY > Asian, and evaluating London vs NY empirically.
  2. **D-R002-02 (Primary Volatility Estimator)**: Normalized Session Range $\text{NSR} = (H - L) / O$. Non-parametric and scale-free.
  3. **D-R002-03 (Wilcoxon Directionality)**: One-sided (greater) for $L > A$ and $NY > A$; two-sided for $L \text{ vs } NY$.
  4. **D-R002-04 (Statistical Unit & Aggregation)**: Indivisible matched daily block triplet $D_i = \langle \text{Asian}_i, \text{London}_i, \text{NY}_i \rangle$. Zero unpaired session pooling.
  5. **D-R002-05 (Multiple Testing Governance)**: Unified Holm-Bonferroni step-down FWER control across the primary confirmatory family ($M = 33$, 11 datasets $\times$ 3 contrasts) at $\alpha = 0.01$. Secondary 4H datasets ($M=9$) isolated from the primary family.
  6. **D-R002-06 (Effect Size Standard)**: Rank-biserial correlation $r_{\text{rb}} \in [-1.0, +1.0]$ with dual reporting of median difference and median ratio.
  7. **D-R002-07 (4H Dataset Relegation)**: 3 4H datasets relegated to secondary exploratory status due to marginal range resolution (2 bars/session).
  8. **D-R002-08 (Temporal Split Definition)**: 50/50 chronological daily block split post-filtering ($N_1 = N_2$).
  9. **D-R002-09 (Hierarchy Acceptance Rule)**: Pattern 3 (Dual Peak Parity over Asia) as confirmatory acceptance standard. Failure to reject $L - NY$ is phrased strictly as no detected difference, not proof of mathematical equality.
  10. **D-R002-10 (Robustness Gate 1)**: Strict cross-asset symbol generalization requiring 100% concordance across all 4 symbols ($S=4$). Fail-closed on missing symbols.
  11. **D-R002-11 (Robustness Gate 2)**: Multi-resolution timeframe stability evaluated per-symbol against native timeframes ($K_s \in \{2, 3, 4\}$) with $\ge 80\%$ threshold (requiring 100% concordance for EUR, GBP, JPY).
  12. **D-R002-12 (Sample Size Floor Policy)**: Operational validity floor $N_r \ge 100$. Insufficient sample units yield `INSUFFICIENT_DATA` / `NOT_EVALUABLE` without fabricated $p$-values.
  13. **D-R002-13 (Bootstrap Architecture & Degeneracy)**: 5-day stationary block BCa bootstrap ($B = 2,000$). Degenerate jackknife acceleration yields `DEGENERATE` / `NOT_AVAILABLE`. Percentile bootstrap retained strictly as an auxiliary diagnostic and never substituted into confirmatory gates.
  14. **D-R002-14 (Session Completeness Rule)**: 80% expected bar coverage rule per session; any session missing $>20\%$ bars results in dropping the entire daily triplet block. Zero imputation or interpolation.
- **ADR Validation**:
  - *Why*: Eliminates data snooping, pseudo-replication, and post-hoc rationalization. Enforces mathematical consistency across statistical units, multiplicity control, and non-parametric effect sizes.
  - *Alternatives Considered*: Unpaired pooling (rejected: violates session dependency within day), universal FDR across exploratory and confirmatory tests (rejected: fails FWER control for primary claims), percentile CI fallback for degenerate BCa (rejected: creates false confidence in uninvertible empirical pivots).
  - *Trade-offs*: Strict 4/4 symbol concordance in Gate 1 increases risk of rejecting the omnibus hypothesis if a single asset diverges, but guarantees uncompromised generalization. 80% completeness threshold discards edge days but guarantees high-fidelity session extremes.
- **Impact**: Full implementation of `src/athena/research/r002/` and comprehensive verification test suite in `tests/research/r002/` with 32/32 R002 tests passing, 155/155 repository research tests passing in 24.5s, 0 mypy strict errors across 22 source files, and 0 ruff linter violations. Mode B real-corpus execution remains strictly unauthorized.

---

### [2026-09-14] DL-0031: Formal Human Ratification of R002 Robustness Gates 3 and 4 Methodology (D-R002-15 & D-R002-16)

- **Context**: During the independent implementation and scientific audit of ATHENA Research Program R002 (`src/athena/research/r002/`), a critical governance gap was identified: while the implementation of Robustness Gate 3 (temporal half-split) and Gate 4 (macro volatility regime invariance) had achieved 100% technical fidelity with the detailed prose in `docs/research/R002_METHODOLOGY_DOSSIER.md`, the underlying methodological standards ($r_{\text{rb}} > 0 \land p < 0.01$ with $N_{\text{era}} \ge 50$ for Gate 3; Lag-1 ATR(14) terciles with $r_{\text{rb}} > 0$ across all 3 terciles and $N_{\text{tercile}} \ge 30$ for Gate 4) were detailed in narrative prose without explicit inclusion in the 14 formally ratified decisions table (`D-R002-01` to `D-R002-14`). The human reviewer was petitioned to explicitly review and formally ratify these two binding decisions.
- **Decision**:
  - **Formal Human Ratification**: The human reviewer explicitly ratified decisions `D-R002-15` and `D-R002-16`, closing the governance gap and establishing a complete 16-decision binding foundation:
    1. **D-R002-15 (Robustness Gate 3 Passing Standard & Minimum-Era Sample Floor)**:
       - Builds on `D-R002-08`: 50/50 chronological daily-block split executed strictly post-filtering ($D_i$).
       - Evaluates primary London > Asian NSR contrast independently in Era 1 and Era 2.
       - Gate 3 PASS requires BOTH eras to satisfy: $r_{\text{rb}} > 0$ AND raw one-sided Wilcoxon $p < 0.01$.
       - Evaluability floor: $N_{\text{era}} \ge 50$ valid non-zero paired daily blocks per era ($N_{\text{total}} \ge 100$).
       - If either era has $N_{\text{era}} < 50$, Gate 3 is classified as `NOT_EVALUABLE` with reason `INSUFFICIENT_ERA_SAMPLE`. Zero p-values or effect sizes are fabricated.
       - Study aggregation: Gate 3 passes if all evaluable confirmatory datasets pass; fails if any fails; `NOT_EVALUABLE` if any is unevaluable.
    2. **D-R002-16 (Robustness Gate 4 Macro Volatility Regime Definition & Passing Standard)**:
       - Volatility Regime Metric: Strictly causal Lag-1 14-day Average True Range ($\text{ATR}_{14, i-1}$) on daily bars ($\text{ATR}_{14, i-1} = \frac{1}{14}\sum_{k=1}^{14}\text{TR}_{i-k}$) with zero lookahead.
       - Stratification: Partitions valid post-filter daily blocks into 3 empirical terciles (Low: $\le 33.3\%$, Medium: $33.3\%\text{--}66.7\%$, High: $> 66.7\%$).
       - Evaluated contrast: London > Asian NSR evaluated independently within each tercile.
       - Passing standard: Gate 4 PASS requires $r_{\text{rb}} > 0$ across ALL THREE terciles (Low, Mid, High). Directional liquidity expansion must hold across all macro volatility regimes.
       - Evaluability floor: Each tercile requires $N_{\text{tercile}} \ge 30$ valid non-zero paired daily blocks ($N_{\text{total}} \ge 90$). If any tercile has $N_{\text{tercile}} < 30$, Gate 4 is classified as `NOT_EVALUABLE` with reason `INSUFFICIENT_TERCILE_SAMPLE`.
       - Multiple testing & p-values: As secondary robustness, NO independent $p$-value requirement is imposed across terciles. Consistency of effect sign ($r_{\text{rb}} > 0$) across all 3 terciles is the ratified standard.
       - Study aggregation: Gate 4 passes if all evaluable confirmatory datasets pass; fails if any fails; `NOT_EVALUABLE` if any is unevaluable.
  - **Implementation Verification**: Confirmed that the existing codebase in `src/athena/research/r002/robustness.py` and `orchestrator.py` already matched `D-R002-15` and `D-R002-16` with 100% fidelity, requiring zero code modifications.
- **ADR Validation**:
  - *Why*: Eliminates ambiguity regarding passing criteria and evaluability floors for secondary robustness. Guarantees that temporal stationarity and volatility regime invariance are judged against objective, pre-specified mathematical hurdles rather than post-hoc evaluation.
  - *Alternatives Considered*:
    - *Omitting p-value threshold in Gate 3 (sign-only consistency)*: Rejected because temporal stationarity requires statistical significance within each independent multi-year regime to guard against sample noise in sub-periods.
    - *Imposing independent p-value thresholds in Gate 4 ($p < 0.01$ in each tercile)*: Rejected because tercile splitting reduces sample size by roughly 67% per bucket, causing severe statistical power attenuation; demanding $p < 0.01$ across three sub-samples would inflate Type II error rates excessively for a secondary robustness check.
    - *Calendar-date temporal splitting*: Rejected in favor of 50/50 post-filter block split (`D-R002-08`) to preserve balanced statistical power ($N_1 = N_2$).
  - *Trade-offs*: The dual $p < 0.01$ requirement in Gate 3 raises the bar for temporal stability, requiring datasets to exhibit sufficiently robust volume expansion across both historical and contemporary periods. The $N_{\text{tercile}} \ge 30$ floor ensures validity while requiring at least 90 valid trading days per dataset for Gate 4 evaluation.
- **Impact**: Resolves the governance gap identified by the independent audit. Methodology dossier `docs/research/R002_METHODOLOGY_DOSSIER.md` updated and ratified across all 16 decisions (`D-R002-01` through `D-R002-16`). All 155 research unit tests pass cleanly. Real-corpus empirical execution remains strictly unauthorized.

---

### [2026-09-15] DL-0032: R002 Final Empirical Closure & Independent Scientific Audit

- **Context**: ATHENA Research Program R002 (*Intraday Session Volatility Hierarchy, Directional Pairwise Contrasts, and Scale Invariance Across Asset Classes*) completed real-corpus empirical study in Mode B across all 14 registered institutional Parquet datasets (11 confirmatory, 3 secondary 4H) under explicit human authorization on commit `1619a6452af1d854eb2fe09b3f327408f305c1e9` (`Execution ID: R002_MODE_B_1789443213`).
- **Decision**:
  - Independent forensic scientific audit (`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`) returned verdict `PASS WITH SCIENTIFIC QUALIFICATIONS`.
  - Re-computed and confirmed 100% mathematical replication of all 33 confirmatory hypothesis tests, all 9 secondary 4H tests, Holm-Bonferroni FWER adjustments ($M=33, \alpha=0.01$), 5-day stationary block BCa bootstrap, and all 4 robustness gates.
  - Confirmed 22/33 significant rejections (11/11 London > Asian, 9/11 NY > Asian, 6/11 London vs NY).
  - Formally recorded scientific qualifications: reclassified Gate 2 from physical "timeframe scale invariance" to a non-independent computational diagnostic of extremum consistency under candle discretization; softened 4H narrative to directionally consistent secondary exploratory evidence; logged DEF-R002-04 (Day-0 ATR boundary condition) as future pre-sample warm-up improvement; maintained strict firewall excluding trading alpha, profitability, and market efficiency claims.
- **Impact**: Concluded Research Program R002 scientifically. Published `docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md`.

---

### [2026-09-15] DL-0033: UI Placeholder View Cleanup & Live API Wiring (TASK-02 / BLK-02)

- **Context**: The Final Integration & Maturity Audit identified that 6 auxiliary UI views (`artifacts`, `reports`, `comparison`, `compute`, `progress`, `search`) rendered static placeholder mockups or simulated meters, creating a misleading unfinished appearance.
- **Decision**:
  - Wired `comparison.js` to `/api/v1/experiments/compare` with dynamic multi-experiment evaluation.
  - Removed simulated trial meters from `compute.js` and cleanly removed it from sidebar navigation.
  - Wired `reports.js` to markdown and HTML tearsheet endpoints with export capabilities.
  - Wired `artifacts.js` to storage and checksum reproducibility verification endpoints.
  - Wired `progress.js` to live WebSocket event streams (`/ws/events`).
  - Wired `search.js` to debounced catalog queries.
- **Impact**: Resolves BLK-02. Eliminates dead routes and static mockups from the production workspace SPA. All workspace views are backed by real backend data.

---

### [2026-09-15] DL-0034: Formalization of Dataset Corpus Availability States and Research Firewall (TASK-03 / BLK-03)

- **Context**: ATHENA targets 24 Symbol $\times$ Timeframe combinations (4 symbols $\times$ 6 canonical timeframes: 1m, 5m, 15m, 1h, 4h, 1d). While 18 combinations have valid real MT5 data and Parquet tables, 6 combinations (EURUSD 15m/1h/4h; GBPUSD 1m; USDJPY 1m/5m) are currently unavailable and represented by 0-byte unpopulated placeholder files on disk. The system required explicit machine-readable states, prevention of empty dataset ingestion, and a strict fail-closed research safety firewall to prevent accidental use or zero-result fabrication.
- **Decision**:
  - **Dataset State Model**: Added `DatasetAvailabilityStatus` enum (`AVAILABLE`, `UNAVAILABLE`, `MISSING`, `INVALID`, `CORRUPT`, `DEFERRED`) in `athena.datasets.models`.
  - **Corpus Manifest Serialization**: Defined `CorpusCellStatus` and `CorpusManifest` in `athena.datasets.models` and implemented `get_corpus_manifest()`, `get_corpus_cell()`, and `normalize_timeframe()` in `DatasetRegistryV3`. Canonical `datasets/registry/registry.json` now formally serializes the complete 24-cell matrix (18 Available with Parquet files and SHA-256 hashes; 6 Unavailable explicitly marked `status: UNAVAILABLE`, `reason: SOURCE_EXPORT_MISSING`, and `research_eligible: false`).
  - **Single Source of Truth**: Preserved `athena.datasets` as the sole canonical dataset platform for ATHENA v3, avoiding any third registry.
  - **Zero-Byte Ingestion Protection**: `DatasetService.import_dataset()` immediately rejects empty (0-byte) source files with `DataIngestionError`.
  - **Research Safety Firewall**: Implemented `DatasetService.validate_for_research(query)` which checks registration, availability status, `research_eligible == True`, and physical Parquet existence (>0 bytes). `ResearchExecutionEngine` enforces this firewall at Stage 1 before generating any experiments: any unavailable or invalid dataset fails closed with `ResearchJobStatus.FAILED` and an explicit error message, preventing empty experiment generation.
  - **REST API & UI Workspace**: Added `GET /api/v1/datasets/corpus` returning the full `CorpusManifest`. Added interactive "Target Corpus Matrix (18/24)" inspector modal and status badges in `datasets.js`.
  - **Zero Data Fabrication**: Zero synthetic data generated, zero external downloads, zero timeframe/symbol substitutions, and zero alteration of raw or Parquet data. R001 and R002 specifications and empirical results remain strictly immutable.
- **Impact**: Resolves BLK-03. Upgrades Area B (Dataset Management) to Production-Ready (4/4). Full test suite passes 665/665 tests (100% green), mypy strict clean (217 files), ruff clean.

---

### [2026-09-17] DL-0037: Offsite Secondary Backup Replication Architecture and Multi-Tier Storage Invariants (ENG-31)

- **Context**: ATHENA primary backups (`scripts/backup_athena.ps1`, DEPLOY-02.4) reside on local `D:\Athena_Backups\`, which shares the same physical disk volume as the live repository (`D:\Athena`). A physical D: drive hardware failure would compromise both authoritative research data and all local recovery snapshots. Technical debt item `ENG-31` mandates offsite secondary replication to independent media.
- **Decision**:
  - **Why**: Protects institutional quantitative research state against physical drive failure, bad sectors, and host volume loss without coupling secondary transfer failures to primary backup success.
  - **Decoupled Two-Tier Engine**: Implemented `scripts/replicate_athena_backup.ps1` and integrated it into `scripts/backup_athena.ps1` via `-EnableSecondaryReplication`. Secondary replication runs strictly as a post-primary step after primary snapshot validation. Primary backups are never rolled back or invalidated by secondary storage failures.
  - **Strict Publication Invariant**: A secondary snapshot is published only after: 1) staging into `<SecondaryTarget>\.staging\<backup_id>`, 2) full direct SHA-256 verification streaming directly from secondary media (`FULL_SHA256` only; weaker `MANIFEST_ONLY` mode rejected), 3) atomic promotion (`Move-Item`) to `snapshots/<backup_id>`, and 4) generation of cryptographic `.replication_complete` marker containing manifest hash and UTC timestamp.
  - **Comprehensive 12-State FSM**: Ratified 12 distinct lifecycle states (`PRIMARY_BACKUP_IN_PROGRESS`, `PRIMARY_BACKUP_FAILED`, `PRIMARY_BACKUP_VERIFIED`, `SECONDARY_DISABLED`, `SECONDARY_UNAVAILABLE`, `SECONDARY_REPLICATION_IN_PROGRESS`, `SECONDARY_REPLICATION_FAILED`, `SECONDARY_VERIFYING`, `SECONDARY_VERIFICATION_FAILED`, `SECONDARY_VERIFIED`, `SECONDARY_CURRENT`, `SECONDARY_STALE`), resolving earlier 8-vs-9 documentation discrepancies.
  - **Concurrency & Mutex Safety**: Enforced named mutex `Global\ATHENA_BACKUP_ENGINE_MUTEX` with 5000ms bounded timeout, exit code 2 on contention, and safe abandoned mutex recovery.
  - **Bounded Retention & Last-Known-Good Protection**: Default quota of 3 snapshots (`SECONDARY_RETENTION_COUNT = 3`), counting strictly verified snapshots. Guarded against deleting the last remaining valid snapshot or newest generation.
  - **Disaster Recovery & Restoration Staging**: Enhanced `scripts/restore_athena.ps1` with `-FromSecondary` switch to enforce full publication invariant verification, and implemented isolated temporary restoration staging (`.restore_staging_<guid>`) with full post-extraction file inventory SHA-256 verification before promoting files to the final destination, guaranteeing the destination is never partially overwritten or corrupted on extraction failure.
  - **Physical vs. Geographic Clarification**: Explicitly documented that attached USB/NVMe drives provide physically independent media protection against host drive failure, but true geographic disaster recovery requires physical transport to an offsite location.
- **Impact**: Closes technical debt item `ENG-31`. Formalized via ADR-0002 (`docs/decisions/ADR-0002-offsite-secondary-backup-replication.md`). All 20 unit tests pass (`tests/unit/test_backup_secondary.py`), and full test suite passes 25/25 backup tests with 0 mypy strict errors across 217 files and 0 ruff violations.

---

### [2026-09-20] DL-0038: Remote API Ingress Rate Limiting & Zero Trust Header Validation (ENG-32 / ENG-32.1 / ENG-32.2)

- **Context**: Enabling remote workspace access over Cloudflare Tunnel (DEPLOY-02.5) requires application-layer defense-in-depth on loopback, ingress rate limiting, zero trust header validation, and compute execution concurrency protection without introducing third-party dependencies or altering immutable quantitative research assets.
- **Decision**:
  1. **Standard Library Zero-Dependency Architecture**: Built `AthenaSecurityMiddleware` and `TokenBucketLimiter` using Python standard library (`hmac`, `ipaddress`, `time.monotonic`, `threading.Lock`). Zero third-party dependencies added (no slowapi, no redis, no pyjwt, no cryptography package).
  2. **Dual-Zone Ingress Trust Model**: Verified loopback binding (`127.0.0.1`, `::1`). Direct non-loopback connections are rejected with `HTTP 403 Forbidden`. Local direct connections without tunnel secret operate in `LOCAL_HOST` zone with identity `localhost`. Requests presenting `X-Athena-Tunnel-Secret` are verified via timing-safe `hmac.compare_digest`; invalid or forged secrets return generic `HTTP 403 Forbidden` with zero information leakage. Authenticated tunnel requests require valid Cloudflare Access email (`Cf-Access-Authenticated-User-Email`); missing or malformed email fails closed with `HTTP 401 Unauthorized`. Identity is conditionally trusted after secret verification.
  3. **Six Resource Protection Tiers**: Implemented thread-safe token bucket rate limiter with approved operational defaults: `HEALTH` (120/min, burst 20), `STATIC_ASSET` (300/min, burst 50), `STANDARD_READ` (120/min, burst 30), `EXPENSIVE_OPERATION` (30/min, burst 5), `EXECUTION` (6/min, burst 2), and `ADMIN_MUTATION` (20/min, burst 5). Environment variable override support provided via `ATHENA_RATE_LIMIT_<TIER>_RATE` and `ATHENA_RATE_LIMIT_<TIER>_BURST`.
  4. **Scoped Execution Concurrency Guard**: Rejects incoming execution triggers (`POST /api/v1/research/submit`, `POST /api/v1/campaigns/{id}/start`) with `HTTP 429 Too Many Requests` (`Retry-After: 30`) when active jobs are in progress. Explicitly preserves unhindered availability for `pause`, `cancel`, `validate`, monitoring, and read endpoints with no global execution lock.
  5. **WebSocket Ceilings**: Enforced maximum 5 concurrent connections per client and 15 total system-wide on `/ws/events`. Excess connections rejected fail-closed with WebSocket status code 1008 before `accept()`, with cleanup in `finally`.
  6. **CORS Preflight & OPTIONS Security Boundary**: CORS restricts browser cross-origin access from wildcard `*` to approved internal origins. Preflight `OPTIONS` requests from allowed origins are handled by outer `CORSMiddleware` without touching protected application state. Direct non-loopback `OPTIONS` requests are rejected with `HTTP 403 Forbidden`. Non-preflight `OPTIONS` return `HTTP 405 Method Not Allowed`.
  7. **Secret Hygiene & Backup Exclusion**: Secrets generated via 32-byte CSPRNG (`RandomNumberGenerator`), stored outside the repository in `C:\ProgramData\cloudflared\`, never logged or returned in API/frontend assets, and explicitly excluded from backup payloads in `scripts/backup_athena.ps1`.
- **Impact**: Closes technical debt item `ENG-32`. Total test suite passes 791/791 tests with 51 dedicated security tests and 5 backup tests, 0 mypy strict errors across 227 files, and 0 ruff violations.

---

### [2026-09-21] DL-0041: Causal Pre-Sample ATR Warm-Up Architecture for Future Research Programs (ENG-33 / DEF-R002-04)

- **Status**: IMPLEMENTED ARCHITECTURE (Awaiting Research Lead Ratification for Future Program Specifications)
- **Context**: During ATHENA Research Program R002, Day 0 of Gate 4 Lag-1 ATR fell back to contemporaneous True Range ($TR_0 = H_0 - L_0$) due to the lack of a pre-sample lead-in window (`DEF-R002-04`). While formally audited in `docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md` and confirmed to have negligible impact (<0.2% of observations) on R002's macroscopic findings, future research programs require complete causal purity and filter stabilization.
- **Decision**:
  1. **Canonical Minimum vs Optional Target**: Enforced canonical minimum pre-sample window of $K \ge 14$ trading days (`CANONICAL_MINIMUM_WARMUP_DAYS = 14`). Supported $K = 28$ trading days as an optional engineering target to reduce initial-state influence (providing ~87.3% attenuation of initial condition under Wilder's recursive smoothing). Explicitly recorded that 28 days is NOT a mandatory research standard until formally ratified by the Research Lead in future study specifications.
  2. **Strict Causal Output Contract**: Emitted volatility proxy is $\text{output}[i] = \text{ATR}_{14, i-1} \in \mathcal{F}_{i-1}$, evaluated strictly at the beginning of study day $i$. Zero contemporaneous session information ($H_i, L_i, C_i$) from day $i$ enters $\text{output}[i]$.
  3. **Mandatory Fail-Closed Semantics**: If pre-sample trading days $< \text{warmup\_days\_required}$, raises `InsufficientPreSampleError` and aborts execution immediately with zero study results emitted. No `fail_closed=False` bypass is exposed.
  4. **Architectural Reuse & Domain Composition**: Reused existing session builders (`R001`'s `SessionBuilder` and `R002SessionBuilder`) rather than creating duplicate session-building systems. Implemented shared infrastructure in `src/athena/research/common/`.
  5. **Permanent Immutability of R001/R002**: R001 and R002 source code, test suites, and empirical checkpoint artifacts remain strictly frozen and unaltered. No synthetic or external unverified market data is introduced.
- **Impact**: Closes technical debt item `ENG-33`. Documented in `ADR-0009`. Verification suite in `tests/research/test_causal_warmup.py` passes 15/15 tests (100% green), total test suite 806/806 tests, strict mypy clean (230 files), and ruff clean.

---

### [2026-09-21] DL-0042: Scale-Dependent Volatility Estimator Infrastructure (ENG-34)

- **Status**: IMPLEMENTED ARCHITECTURE (Awaiting Research Lead Ratification for Future Program Specifications)
- **Context**: In ATHENA Research Program R002, Gate 2 evaluated timeframe consistency across $1\text{m}, 5\text{m}, 15\text{m}$, and $1\text{h}$ candles using the Normalized Session Range ($\text{NSR} = (H - L) / O$). Empirical testing revealed identical session ranges across timeframes for complete data sessions. As recognized in `TECHNICAL_DEBT.md` (ENG-34), `docs/V1_1_BACKLOG.md`, and `DL-0032`, this concordance is a mathematical artifact of the extremum operator over a fixed interval: $\max(A \cup B) = \max(\max A, \max B)$. Fixed-window extremum statistics cannot detect physical scale dependence, diffusion variations, or market microstructure noise.
- **Decision**:
  1. **Core Mathematical Estimators**: Implemented pure, deterministic calculators for Realized Variance ($RV = \sum r_k^2$), Realized Volatility ($RVOL = \sqrt{RV}$), and finite-sample corrected Bipower Variation ($BV = \frac{\pi}{2} \frac{N}{N-1} \sum |r_k||r_{k-1}|$) alongside jump variation ($JV = \max(0, RV - BV)$) in `src/athena/research/common/scale/`.
  2. **Strict Scale Semantics**: Explicitly distinguished and serialized `SAMPLING_INTERVAL` ($\Delta t$), `AGGREGATION_HORIZON` ($\tau$), and `ROLLING_WINDOW`. Every result and provenance record specifies its exact scale definition.
  3. **Session and Gap Isolation**: Intersession jumps, weekend gaps (Friday close to Monday open), and overnight halts are strictly separated from intrasession returns. Intersession variance is tracked independently and never conflated with intraday continuous path variance.
  4. **Deterministic Scale Sampling & Subsampling**: Non-overlapping aggregation groups high-frequency bars into integer-multiple target scales. Deterministic shifted-grid subsampling averages realized variance across all $k$ partition shifts without stochastic elements.
  5. **Multi-Scale Diagnostics**: Implemented `VolatilitySignatureAnalyzer` to produce signature curves and estimate microstructure noise variance $\hat{\sigma}_\epsilon^2$. Implemented `VarianceScalingEstimator` for multi-horizon variance ratios $VR(q)$ and OLS scaling exponent $\alpha = 2H$, with explicit disclaimers that $\alpha$ is a descriptive scaling diagnostic, not causal proof of momentum or mean-reversion.
  6. **Fail-Closed Semantics & Provenance**: Non-chronological timestamps, duplicates, non-finite values (`NaN`, `Inf`), non-positive prices, and invalid scales raise explicit domain errors (`TimestampOrderError`, `InvalidPriceError`, `UnsupportedScaleError`, `InsufficientObservationsError`). Every result produces a deterministic SHA-256 cryptographic provenance hash.
  7. **Preservation of Historical Assets**: R001 and R002 remain 100% frozen and immutable. ENG-34 does not alter R002 Gate 2 results post-hoc.
- **Impact**: Closes technical debt item `ENG-34`. Documented in `ADR-0010`. Verification suite in `tests/research/test_scale_estimators.py` passes 26/26 tests (100% green), full test suite 832/832 tests, mypy strict clean (236 source files), and ruff clean.

