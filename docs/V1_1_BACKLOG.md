# ATHENA v1.1 Backlog & Technical Debt Reconciliation

## Purpose

This document establishes the formal post-release engineering baseline for ATHENA v1.1. Following the official release of ATHENA v1.0.0 (commit `a4056c298ca300ec59822171cad6477f9c50a805`), all open technical debt and future enhancement proposals are reconciled, categorized, and prioritized into a structured backlog.

ATHENA v1.0.0 is an immutable scientific and engineering baseline. No retroactive alterations to v1.0.0 code, frozen research specifications, or empirical artifacts are permitted. All items outlined herein belong strictly to the v1.1+ development cycle and require explicit human direction, scoping, and governance before implementation.

---

## v1.0 Baseline

- **Release Version**: `v1.0.0` (Package `athena` v2.0.0 per PEP 621; Model A Dual Version Semantics ratified in `DL-0036` and `docs/V1_1_VERSION_GOVERNANCE.md`)
- **Release Commit SHA**: `a4056c298ca300ec59822171cad6477f9c50a805`
- **Release Tag**: `refs/tags/v1.0.0` (Annotated tag object `7378b930e6ff1bf69f9e82da7b6de9e73db352a9`)
- **Target Commit Verification**: `git rev-parse v1.0.0^{commit}` evaluates strictly to `a4056c298ca300ec59822171cad6477f9c50a805`
- **Runtime & Tooling Baseline**:
  - Python: `3.12.13` (Virtual environment: `.venv312`)
  - Pytest: `9.1.1` (665 passing tests, 1 deselected, 2 warnings)
  - Mypy: `1.20.2` (Strict type checking, 217 source files clean)
  - Ruff: `0.16.6` (0 linter errors, 0 formatting errors)
- **Data Corpus Baseline**:
  - Target Matrix: 24 asset/timeframe combinations across 4 institutional symbols (`XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`)
  - Available: 18 combinations (100% verified ZSTD Parquet with SHA-256 manifest integrity)
  - Unavailable: 6 combinations (EURUSD 15m/1h/4h, GBPUSD 1m, USDJPY 1m/5m registered as `UNAVAILABLE` with `SOURCE_EXPORT_MISSING`)
  - Stage 1 Research Safety Firewall: Active and fail-closed
- **Empirical Research State**:
  - Research Program R001 (*Market Session Structure*): Mode B completed on 14 eligible datasets; independent forensic audit verdict `PASS WITH SCIENTIFIC QUALIFICATIONS` (tagged `r001-empirical-complete`)
  - Research Program R002 (*Session Volatility Hierarchy & Scale Invariance*): Mode B completed on 14 eligible datasets (11 confirmatory, 3 secondary 4H); independent forensic audit verdict `PASS WITH SCIENTIFIC QUALIFICATIONS`

---

## Open Engineering Debt

All 7 technical debt items open at the release of v1.0.0 were explicitly classified as non-blocking for release. Below is their exhaustive post-release audit:

### ENG-11 — Multi-Experiment Grid/Random Orchestrator
- **Category / Area**: ENGINEERING / RESEARCH ENGINE
- **Current Status**: Open
- **Original Reason**: To enable automated hyperparameter optimization across parameter grids or random distributions with multi-hypothesis statistical corrections.
- **Why Deferred**: The manual single-hypothesis pipeline runner and campaign-level grid search within `ResearchExecutionEngine` were fully sufficient for R001 and R002.
- **Current Relevance**: High for future strategy research (R003+). Facilitates systematic parameter exploration without ad-hoc scripting.
- **Dependencies**: Depends on `athena.validation.dsr` (Deflated Sharpe Ratio) and `athena.runner.PipelineRunner`.
- **Risk if Implemented Incorrectly**: Selection bias / p-hacking if multi-testing corrections (DSR, Family-Wise Error Rate) fail to properly account for the effective number of trials ($N$).
- **Suggested Priority**: MEDIUM
- **Suggested v1.1 Milestone**: v1.1.0-M2 (Strategy Optimization & Calibration Engine)
- **Governance Approval Required**: YES — ADR required to formalize search space bounding, sampling seed determinism, and multiple testing penalties.
- **Human / User Decision Required**: YES — Approval of exploration bounds and computational budget.
- **External Data / Infrastructure Required**: NO — Operates on existing local datasets.

### ENG-12 — Diagnostic Charting & Tearsheet Visualizations
- **Category / Area**: UX / REPORTING
- **Current Status**: Open
- **Original Reason**: To embed interactive or static SVG/PNG charts (Walk Forward windows, CPCV path reconstructions, Monte Carlo distributions) directly into HTML tearsheets and Markdown summaries.
- **Why Deferred**: Existing text/table-based Markdown reports and HTML tearsheets present all quantitative statistical metrics and p-values accurately without visualization dependencies.
- **Current Relevance**: Medium. Enhances visual inspection of non-linear drawdowns and bootstrap tails for quantitative researchers.
- **Dependencies**: Depends on existing validation artifact JSON schemas emitted by `WalkForwardValidator`, `CPCVValidator`, and `MonteCarloValidator`.
- **Risk if Implemented Incorrectly**: Visual misrepresentation of un-rebased equity curves or heavy-tail quantiles; introduction of heavy browser dependencies.
- **Suggested Priority**: LOW
- **Suggested v1.1 Milestone**: v1.1.0-M3 (Reporting Diagnostics)
- **Governance Approval Required**: NO — Reporting enhancements do not alter inferential statistics or data contracts.
- **Human / User Decision Required**: NO — Standard frontend/reporting polish.
- **External Data / Infrastructure Required**: NO.

### ENG-31 — Offsite Secondary Backup Replication
- **Category / Area**: INFRASTRUCTURE / DISASTER RECOVERY
- **Current Status**: Open
- **Original Reason**: `scripts/backup_athena.ps1` creates atomic backups in `D:\Athena_Backups\`, which resides on the same physical NVMe drive (D:) as the primary repository.
- **Why Deferred**: The primary backup engine functions reliably, validates SHA-256 manifests, enforces disk space safeguards, and passed isolated unit tests.
- **Current Relevance**: High for operational survivability against physical hardware failure.
- **Dependencies**: Requires secondary physical storage media (external USB NVMe drive) or private network-attached storage (NAS).
- **Risk if Implemented Incorrectly**: Risk of backup job stalling if remote mount drops; accidental credential leakage if cloud sync is misconfigured.
- **Suggested Priority**: HIGH
- **Suggested v1.1 Milestone**: v1.1.0-M1 (Operational Hardening)
- **Governance Approval Required**: NO — Operational infrastructure task.
- **Human / User Decision Required**: YES — Selection and provisioning of target secondary physical drive or remote path.
- **External Data / Infrastructure Required**: YES — Secondary storage device or endpoint.

### ENG-32 — Remote API Ingress Rate Limiting & Zero Trust Header Validation
- **Category / Area**: SECURITY / ZERO TRUST
- **Current Status**: Open
- **Original Reason**: To add application-layer defense-in-depth on loopback `127.0.0.1:8000` by enforcing rate limits and validating Cloudflare Access identity headers (`Cf-Access-Authenticated-User-Email`).
- **Why Deferred**: ATHENA Uvicorn server binds strictly to private loopback (`127.0.0.1:8000`) with no public port forwarding; Cloudflare Access edge enforces institutional Google SSO authentication before forwarding traffic via `cloudflared`.
- **Current Relevance**: Medium. Protects against local workstation request bursts or tunnel header tampering.
- **Dependencies**: FastAPI middleware stack (`starlette.middleware`).
- **Risk if Implemented Incorrectly**: Accidental rejection of legitimate local automation requests or broken WebSocket telemetry if rate limiting thresholds are too aggressive.
- **Suggested Priority**: MEDIUM
- **Suggested v1.1 Milestone**: v1.1.0-M1 (Operational Hardening)
- **Governance Approval Required**: NO — Standard software security hardening.
- **Human / User Decision Required**: NO.
- **External Data / Infrastructure Required**: NO.

### ENG-33 — R002 ATR Day-0 Pre-Sample Warm-Up (DEF-R002-04)
- **Category / Area**: RESEARCH / DATA QUALITY
- **Current Status**: Open
- **Original Reason**: Day 0 of Gate 4 ATR(14) calculation currently falls back to contemporaneous $TR_0$ (<0.2% edge condition).
- **Why Deferred**: Formally audited in `docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`; impact was confirmed negligible (<0.2% of sample), and R002 passed audit under explicit qualification.
- **Current Relevance**: Medium. Ensures future research programs (R003+) initialize causal Lag-1 ATR using a dedicated pre-sample window of $\ge 14$ days.
- **Dependencies**: Applied only to future research program pipelines. R001 and R002 code and results remain frozen.
- **Risk if Implemented Incorrectly**: Modifying frozen R001 or R002 source code or invalidating historical study hashes.
- **Suggested Priority**: LOW
- **Suggested v1.1 Milestone**: v1.1.0-M2 (Future Research Framework)
- **Governance Approval Required**: YES — Research program specification update for subsequent studies.
- **Human / User Decision Required**: YES — Research Lead approval of pre-sample window requirements.
- **External Data / Infrastructure Required**: NO.

### ENG-34 — Scale-Dependent Volatility Estimator Infrastructure
- **Category / Area**: RESEARCH METHODOLOGY
- **Current Status**: Open
- **Original Reason**: R002 Gate 2 demonstrated that fixed-window extremum ranges $(H - L)$ over 8-hour sessions are mathematically identical regardless of candle discretization. True physical scale invariance requires sampling-frequency-dependent estimators (realized variance at step $\Delta t$, signature plots, Hurst exponent estimators).
- **Why Deferred**: R002 was frozen to test its ratified hypothesis specifications; redefining the test post-hoc would constitute Texas Sharpshooter fallacy.
- **Current Relevance**: High for theoretical quantitative market structure research.
- **Dependencies**: High-frequency intraday datasets (M1, M5).
- **Risk if Implemented Incorrectly**: High risk of numerical instability, microstructure noise contamination, or biased volatility signatures at fine timescales ($\Delta t \to 0$).
- **Suggested Priority**: MEDIUM
- **Suggested v1.1 Milestone**: v1.1.0-M2 (Advanced Volatility Diagnostics)
- **Governance Approval Required**: YES — Formal research specification, methodology dossier, and human scientific ratification.
- **Human / User Decision Required**: YES — Research Lead ratification.
- **External Data / Infrastructure Required**: NO.

### ENG-35 — Institutional MT5 Export Acquisition for 6 Corpus Combinations
- **Category / Area**: DATA ACQUISITION / CORPUS
- **Current Status**: Deferred
- **Original Reason**: 6 out of 24 planned target matrix cells (EURUSD 15m/1h/4h, GBPUSD 1m, USDJPY 1m/5m) lack raw broker exports.
- **Why Deferred**: ATHENA scientific governance strictly forbids synthetic data, web scraping proxies, or unverified public CSVs. Requires genuine institutional MT5 terminal exports.
- **Current Relevance**: High for achieving complete 24/24 corpus matrix coverage.
- **Dependencies**: Requires manual or automated export from a live institutional MetaTrader 5 broker terminal.
- **Risk if Implemented Incorrectly**: Ingestion of low-quality or corrupt broker data; timestamp desynchronization across brokers.
- **Suggested Priority**: MEDIUM
- **Suggested v1.1 Milestone**: v1.1.0-M1 (Data Acquisition)
- **Governance Approval Required**: YES — Formal data contract verification and SHA-256 ingestion audit.
- **Human / User Decision Required**: YES — Sourcing and exporting from broker terminal.
- **External Data / Infrastructure Required**: YES — MetaTrader 5 institutional broker terminal connection.

---

## Backlog Classification Matrix

| ID | Area | Description | Priority | Dependency | Governance Required | External Dependency |
|:---:|:---|:---|:---:|:---|:---:|:---:|
| **ENG-31** | INFRASTRUCTURE | Secondary offsite/external USB backup replication engine | HIGH | Storage hardware | NO | Secondary Storage (USB/NAS) |
| **ENG-32** | SECURITY | Ingress rate limiting & Cloudflare Access header validation | MEDIUM | None (Middleware) | NO | None |
| **ENG-35** | DATA | Institutional MT5 broker export acquisition for 6 missing cells | MEDIUM | None (Broker Feed) | YES | Institutional MT5 Broker Terminal |
| **ENG-11** | ENGINEERING | Multi-experiment grid/random orchestrator with DSR | MEDIUM | None | YES | None |
| **ENG-34** | RESEARCH | Scale-dependent volatility estimators (Realized Variance, Hurst) | MEDIUM | None | YES | None |
| **ENG-33** | RESEARCH | Causal Lag-1 ATR pre-sample warm-up ($\ge 14$ days) for R003+ | LOW | None | YES | None |
| **ENG-12** | UX / REPORTING | Diagnostic charts (Walk Forward, CPCV, Monte Carlo) in tearsheets | LOW | None | NO | None |

---

## Dependency Graph

```mermaid
flowchart TD
    subgraph Infrastructure_Security["Infrastructure & Security (Independent Operations)"]
        ENG31["ENG-31: Secondary Offsite Backup Replication\n(Target: Secondary USB / NAS)"]
        ENG32["ENG-32: Zero Trust Header Validation & Rate Limiting\n(Target: FastAPI Middleware)"]
    end

    subgraph Data_Governance["Data Governance (External Acquisition)"]
        ENG35["ENG-35: Institutional MT5 Broker Export Acquisition\n(EURUSD 15m/1h/4h, GBPUSD 1m, USDJPY 1m/5m)"]
        Corpus24["Complete 24-Cell Target Matrix Formalized"]
        ENG35 --> Corpus24
    end

    subgraph Future_Research["Future Research & Methodology Framework (R003+)"]
        ENG33["ENG-33: Causal ATR Pre-Sample Warm-Up Engine"]
        ENG34["ENG-34: Scale-Dependent Volatility Estimator Infrastructure\n(Realized Variance, Signature Plots)"]
        R003Spec["R003 Methodology Dossier & Research Spec"]
        ENG33 --> R003Spec
        ENG34 --> R003Spec
    end

    subgraph Experimentation_Optimization["Strategy Experimentation & Reporting"]
        ENG11["ENG-11: Multi-Experiment Orchestrator\n(Grid/Random Search + DSR Correction)"]
        ENG12["ENG-12: Diagnostic Charting in Tearsheets\n(WF, CPCV, Monte Carlo Plots)"]
        ENG11 -.-> ENG12
    end

    Corpus24 -. Cross-validation on complete corpus .-> R003Spec
```

### Dependency Analysis:
- **Independent Operational Tracks**:
  - `ENG-31` and `ENG-32` have zero dependencies on research engines or dataset acquisition and can be executed independently.
  - `ENG-12` has zero dependencies on other backlog items and operates strictly on existing validation schemas.
- **Research Methodology Track**:
  - `ENG-33` and `ENG-34` feed directly into the methodology requirements for future Research Program R003. They must NOT touch `src/athena/research/r001/` or `src/athena/research/r002/`.
- **Data Track**:
  - `ENG-35` is strictly decoupled from code changes and awaits genuine external broker exports. When acquired, it enables 24-cell coverage for future studies.

---

## Research Governance Requirements

| Item | Affects Existing R001/R002? | Alters Future Research? | Requires ADR? | Requires Frozen Spec? | Requires New Dataset? | Requires New Statistical Validation? |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **ENG-11** | NO (Frozen) | YES | YES | NO (Framework-level) | NO | YES (DSR Multi-Test Penalty) |
| **ENG-12** | NO (Frozen) | NO | NO | NO | NO | NO (Pure Visualization) |
| **ENG-31** | NO | NO | NO | NO | NO | NO |
| **ENG-32** | NO | NO | NO | NO | NO | NO |
| **ENG-33** | NO (Frozen) | YES (R003+) | NO | YES (R003 Dossier) | NO | YES (Warm-up Bounds Check) |
| **ENG-34** | NO (Frozen) | YES (R003+) | YES | YES (R003 Dossier) | NO | YES (Continuous Sampling) |
| **ENG-35** | NO (Frozen) | YES (Expands Corpus) | NO | NO | YES (6 MT5 Exports) | YES (Stage 1 Safety Firewall Audit) |

---

## Data Dependencies

### Status of 24-Cell Quantitative Research Corpus

The canonical target matrix consists of 24 combinations (4 instruments $\times$ 6 intraday timeframes):

1. **Available & Eligible (18 Combinations)**:
   - `XAUUSD`: M1, M5, M15, H1, H4, D1 (6/6 Complete)
   - `EURUSD`: M1, M5, D1 (3/6 Complete)
   - `GBPUSD`: M5, M15, H1, H4, D1 (5/6 Complete)
   - `USDJPY`: M15, H1, H4, D1 (4/6 Complete)

2. **Unavailable & Deferred under ENG-35 (6 Combinations)**:
   - `EURUSD` M15 (`DS_000019`) — Source export missing
   - `EURUSD` H1 (`DS_000020`) — Source export missing
   - `EURUSD` H4 (`DS_000021`) — Source export missing
   - `GBPUSD` M1 (`DS_000022`) — Source export missing
   - `USDJPY` M1 (`DS_000023`) — Source export missing
   - `USDJPY` M5 (`DS_000024`) — Source export missing

### Data Acquisition Governance Rules:
- **Zero Synthetic Data**: Synthetic data is strictly barred from empirical research.
- **Zero Scraping / Public Aggregator Proxies**: Kaggle, free web dumps, and retail web scrapers are prohibited due to uncertain provenance and tick-rounding errors.
- **Institutional MT5 Feed**: Exports must originate directly from an institutional MetaTrader 5 broker terminal matching existing data conventions (UTC timestamping, zero spread inflation).
- **Mandatory Ingestion Gates**: Newly imported datasets must pass `DataLoader` sanity checks, `DataCleaner` monotonic time and anomaly audits, and be registered in `datasets/registry/registry.json` with cryptographic SHA-256 verification before being unlocked by `DatasetService`.

---

## Security Backlog

### ENG-32 Audit & Scope
- **Current Protection**:
  - FastAPI web server binds strictly to `127.0.0.1:8000` (loopback interface).
  - Cloudflare Tunnel (`cloudflared`) creates an encrypted outbound tunnel to Cloudflare Edge.
  - Cloudflare Zero Trust enforces mandatory identity authentication (Google Workspace SSO) before any traffic is proxied through the tunnel.
  - Secret isolation: `NVIDIA_API_KEY` is loaded exclusively from environment variables with no exposure to logs or client bundles.
- **Identified Limitations**:
  - The local application does not inspect HTTP request headers injected by Cloudflare Access (`Cf-Access-Authenticated-User-Email`, `Cf-Access-Jwt-Assertion`).
  - No per-IP or per-token rate limiting is enforced in the FastAPI application layer.
- **Proposed v1.1 Scope**:
  - Implement a zero-dependency FastAPI middleware (`AthenaSecurityMiddleware`) to:
    1. Parse and log the authenticated user email from `Cf-Access-Authenticated-User-Email`.
    2. Enforce a token bucket rate limiter (e.g. 60 requests/minute per client identity) to prevent denial-of-service on local hardware.
    3. Return structured `429 Too Many Requests` responses with `Retry-After` headers.

---

## Infrastructure Backlog

### ENG-31 Audit & Scope
- **Current Architecture**:
  - PowerShell backup script (`scripts/backup_athena.ps1`) performs atomic 2-phase staging.
  - Backups preserve bitwise-identical Parquet files, experiment artifacts, and configuration.
  - Cryptographic validation via `manifest.json` SHA-256 digests.
  - Disk space safeguard enforces a minimum free disk space threshold (default: 2.0 GB).
- **Identified Limitations**:
  - Both source repository (`D:\Athena`) and backup directory (`D:\Athena_Backups`) reside on the same physical volume (`D:`).
  - Physical NVMe controller failure or volume corruption would destroy both primary data and backups simultaneously.
- **Proposed v1.1 Scope**:
  - Enhance `scripts/backup_athena.ps1` with an optional `-SecondaryDestinationPath` parameter.
  - Support automatic post-backup replication to external physical storage (e.g., `E:\Athena_Backups_Offsite\` or network share) with byte-level verification.

---

## UX / Diagnostics

### ENG-12 Audit & Scope
- **Current State**:
  - Research results are rendered in high-density text and Markdown tables (`docs/research/`).
  - Web tearsheets present all quantitative statistical metrics, sample sizes, and p-values.
- **Proposed v1.1 Enhancements**:
  - Embed lightweight SVG/HTML charts directly into generated research tearsheets:
    - **Walk Forward**: Rolling Sharpe vs OOS rebased equity curves.
    - **CPCV**: Combinatorial path fan charts showing 5th, 50th, and 95th percentile drawdowns.
    - **Monte Carlo**: Empirical distribution histograms overlaid with stationary bootstrap confidence bands.

---

## Deferred Items

The following items are officially deferred from v1.0 and tracked in this v1.1 backlog:
- **`ENG-35`**: Institutional MT5 Export Acquisition for 6 Corpus Combinations (deferred pending external broker export availability).
- **Research Program R003**: Formalization and execution deferred pending human scientific direction and methodology dossier approval.

---

## Rules for v1.1 Development Work

All engineering and research activities in the v1.1 cycle must adhere to the following non-negotiable rules:

1. **v1.0.0 Release Immutability**:
   The Git tag `v1.0.0` points strictly to commit `a4056c298ca300ec59822171cad6477f9c50a805`. It must NEVER be moved, deleted, re-tagged, or updated.
2. **Permanent Engineering Workflow**:
   Every change must follow the 14-step governance cycle:
   $$\text{Analysis} \to \text{Plan} \to \text{Approval} \to \text{Implementation} \to \text{Tests} \to \text{Mypy} \to \text{Ruff} \to \text{Docs} \to \text{Tech Debt} \to \text{Decision Log} \to \text{Changelog} \to \text{Commit} \to \text{Push} \to \text{Clean Tree}$$
3. **Strict Research Governance**:
   No research engine modifications may be made without a written, peer-reviewed, and frozen research specification. Historical research programs (R001, R002) are closed and immutable.
4. **Data Authenticity**:
   All production research must execute exclusively against real institutional market data. Synthetic data is restricted to unit test suites.
5. **Zero Live Trading**:
   ATHENA is historical research infrastructure. It does not and will not connect to live broker order routing or automated execution endpoints.
6. **Mandatory Quality Gates**:
   - Pytest: 100% green across all existing and new tests.
   - Mypy: Strict mode across 100% of source files with zero errors.
   - Ruff: Zero linting and zero formatting violations.
   - Clean Working Tree: Clean git status before and after every task.
7. **Ratified Version Governance (Model A — Dual Version Semantics)**:
   Git tags represent platform milestone releases (`v1.0.0`, `v1.1.0`, etc.). The Python package represents architecture and codebase generation (`2.0.0` for ATHENA v2 per PEP 621). Package-derived surfaces (FastAPI, health endpoint, UI header badge, backup manifest, reporting metadata) report `2.0.0`. Do not alter package version without explicit project owner version governance review.
