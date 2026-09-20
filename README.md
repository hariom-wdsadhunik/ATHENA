# ATHENA

> **ATHENA is a research-first quantitative experimentation platform designed for systematically testing market-structure hypotheses on historical market data.**

[![CI Build](https://github.com/ATHENA-Research-Lab/ATHENA/actions/workflows/ci.yml/badge.svg)](https://github.com/ATHENA-Research-Lab/ATHENA/actions)
![Version](https://img.shields.io/badge/version-v1.0.0-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg)
![Architecture](https://img.shields.io/badge/architecture-9--Level%20Layered-orange.svg)
![Status](https://img.shields.io/badge/status-Released-success.svg)

---

## What is ATHENA?

ATHENA is a scientific quantitative research laboratory built to bridge the gap between financial hypothesis generation and rigorous, zero-leakage statistical verification. Rather than serving as an automated trading bot or curve-fitting backtester, ATHENA provides an audited, end-to-end environment for scientific quantitative discovery.

ATHENA seamlessly integrates seven core research pillars:

- **Immutable Data Ingestion**: High-fidelity historical MT5 candle data sanitization and Parquet storage with SHA256 integrity contract validation.
- **Zero-Leakage Feature Engineering**: Registry-backed feature transformers equipped with explicit temporal isolation and look-ahead audits.
- **Rigorous Statistical Validation**: Inferential statistical engines including Probabilistic Sharpe Ratio (PSR), Deflated Sharpe Ratio (DSR), Combinatorial Purged Cross-Validation (CPCV), Walk-Forward Analysis, and Monte Carlo return resampling.
- **Campaign Orchestration**: Multi-experiment grid and random search engines managing lifecycle execution and atomic state persistence.
- **Knowledge Graph Provenance**: Graph-based research artifact indexing, edge relationship tracking, and contradiction detection with an interactive visualizer (`graph.js`).
- **Grounded AI Scientist**: An AI-assisted research proposal subsystem operating on verifiable `EvidenceBundle` contexts with deterministic citation verification gates.
- **Human-in-the-Loop Governance**: Strict approval boundaries guaranteeing that AI agents cannot dispatch campaigns or execute experiments without explicit human approval.

> [!IMPORTANT]
> **Scientific Boundary**: ATHENA is a historical quantitative research platform. It is **NOT** a live trading system, does **NOT** place live market orders, and does **NOT** connect to broker execution endpoints. Research conclusions are derived strictly from empirical market data, never synthetic test fixtures.

---

## Research Loop

ATHENA executes a structured, iterative scientific research loop. Every cycle originates from empirical data and formal hypothesis formulation, proceeding through deterministic execution and statistical validation before reaching the Knowledge Graph and AI Scientist.

```mermaid
flowchart TD
    Data["Authoritative Market Data\n(MT5 / Parquet Corpus)"] --> RQ["Research Question\n(e.g., R001 Session Structure)"]
    RQ --> Hyp["Hypothesis Formulation\n(H1–H5 Specifications)"]
    Hyp --> Exp["Experiment Execution\n(PipelineRunner / Campaign Engine)"]
    Exp --> Val["Statistical Validation\n(Friedman, Wilcoxon, DSR, CPCV)"]
    Val --> Evid["Evidence Artifacts\n(SHA256 Fingerprinted Reports)"]
    Evid --> KG["Knowledge Graph Engine\n(Nodes, Edges, Contradictions)"]
    KG --> Sci["Scientist Subsystem\n(EvidenceBundle & Citation Gate)"]
    Sci --> Gate{"Human Approval Gate\n(Non-Negotiable Boundary)"}
    Gate -- Approved --> Campaign["Campaign Dispatch Bridge"]
    Campaign --> Exp
    Gate -- Rejected --> Refine["Proposal Refinement"]
```

### Human-in-the-Loop Approval Boundary
The LLM Scientist acts strictly as an **evidence interpreter** and **research proposal generator**—it is **NOT** the arbiter of empirical truth. AI agents can analyze findings, compute citations, and submit typed `ValidatedResearchProposal` objects, but **CANNOT** create campaigns, execute code, or modify platform state without explicit human approval.

---

## Core Capabilities

| Capability | Status | Description |
| :--- | :---: | :--- |
| **Dataset Management** | **COMPLETE** | Immutable MT5 raw data ingestion, Parquet conversion, SHA256 integrity verification, 24-cell corpus matrix formalization. |
| **Experiment Execution** | **COMPLETE** | Dynamic component registration, zero-leakage feature pipeline audits, trade simulation. |
| **Statistical Validation** | **COMPLETE** | Probabilistic Sharpe Ratio (PSR), Deflated Sharpe Ratio (DSR), CPCV, Walk-Forward, Monte Carlo. |
| **Parameter Sweep Orchestrator** | **COMPLETE** | High-dimensional parameter exploration (`athena.orchestration`) supporting Grid/Random search, in-memory dataset reuse, atomic checkpointing, and DSR multiple-testing corrections (ENG-11). |
| **Diagnostic Charting & Tearsheets**| **COMPLETE** | Zero-dependency pure-Python vector SVG visualizer emitting 10 standalone diagnostic charts (Walk-Forward, CPCV, Monte Carlo, DSR probability gauge) and responsive HTML tearsheets (ENG-12). |
| **Campaign Manager** | **COMPLETE** | Multi-experiment grid/random search orchestration with atomic state persistence. |
| **Knowledge Graph** | **COMPLETE** | Research provenance graph indexing, contradiction engine, SVG interactive visualizer (`graph.js`). |
| **Scientist / LLM Integration** | **COMPLETE** | Grounded `EvidenceBundle`, offline `CitationValidator`, NVIDIA NIM provider, deterministic fallback. |
| **Autonomous Research Loop** | **COMPLETE** | Human-gated proposal-to-campaign dispatch bridge with strict authorization boundaries. |
| **Private Host Deployment** | **COMPLETE** | FastAPI server bound to loopback `127.0.0.1:8000`, Cloudflare Tunnel & Zero Trust SSO ingress. |
| **Backup & Recovery System** | **COMPLETE** | Local 2-phase atomic staging PowerShell backup engine (`D:\Athena_Backups\`) and offsite secondary replication (`scripts/replicate_athena_backup.ps1`, ENG-31). |
| **Research Program (R001)** | **COMPLETE** | Market Session Structure empirically verified and closed under independent audit (PASS WITH SCIENTIFIC QUALIFICATIONS). |
| **Research Program (R002)** | **COMPLETE** | Session Volatility Hierarchy & Scale Invariance closed under independent audit (PASS WITH SCIENTIFIC QUALIFICATIONS). |

---

## Scientific Integrity

Scientific integrity is the core foundational principle of ATHENA. Every component is engineered to prevent self-deception, backtest overfitting, look-ahead bias, and false discovery.

- **Empirical Data vs. Deterministic Test Fixtures**: Production research conclusions are derived strictly from validated, registered empirical market datasets stored in local institutional MT5 Parquet storage (`datasets/parquet/`), protected by cryptographic SHA-256 integrity and excluded from git tracking. Automated CI environments execute strictly against isolated, deterministic test fixtures (`tmp_path`). Test fixtures never enter the production dataset catalog, are never used in empirical research programs (R001/R002), and CI makes no claim of possessing the private empirical research corpus. Physical corpus validation is explicitly partitioned under the `@pytest.mark.corpus` test marker for dedicated local research environments.
- **Immutable Raw Data**: Raw MT5 CSV source files are read-only and immutable. Derived `.parquet` tables are tagged with SHA256 content hashes.
- **Deterministic Reproducibility**: Experiments use fixed random seeds, frozen Pydantic schemas, and explicit versioning to guarantee bitwise reproducible outputs.
- **No Silent Exception Swallowing**: All data parsing, calculation, and model execution steps fail closed with context-wrapped exceptions.
- **Missing Data Semantics**: Missing data is explicitly distinguished from zero values (`float | None`). Data availability does not imply statistical sufficiency.
- **Repeated-Measures Methodology**: Intraday session observations within the same trading day are treated as repeated measurements, evaluated via blocked non-parametric tests (Friedman ANOVA, paired Wilcoxon).
- **Multiple-Testing Corrections**: Family-wise error rates and false discovery rates are controlled using Holm-Bonferroni step-down adjustments and Deflated Sharpe Ratio (DSR) metrics.
- **Effect Sizes & Confidence Intervals**: Reporting requires explicit effect size calculations and confidence interval estimation alongside $p$-values.

### Architectural Lesson: Data Availability vs. Statistical Sufficiency
A core lesson from R001 Phase 1 development was the strict firewall between **Data Availability** and **Statistical Sufficiency**:
- `TradingDayBlock` represents raw **data presence** across timeframes (e.g. nominal bar count presence for M1, M5, M15, H1, H4) without imposing arbitrary completeness filters (such as requiring an arbitrary 80% bar count).
- **Statistical engines** (Phase 2 $H_1$/$H_2$) apply hypothesis-specific sufficiency criteria during inference, preserving data availability fidelity without distorting multi-timeframe domain representations.

---

## Research Programs — Empirical Status & Governance

ATHENA has executed two comprehensive, multi-asset empirical research programs under strict scientific governance. Both programs are scientifically closed under independent forensic audits.

### R001 — Market Session Structure
- **Research Question**: *"Do FX and Gold exhibit statistically significant differences in intraday market behavior across Asian, London, and New York sessions, and are those differences robust across symbols and timeframes?"*
- **Status**: **COMPLETE** — Scientifically closed under independent forensic audit ([`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`](docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md)) with verdict **`PASS WITH SCIENTIFIC QUALIFICATIONS`**.
- **Scope & Methodology**: Executed in Mode B across all 14 eligible intraday datasets (5 XAUUSD, 2 EURUSD, 4 GBPUSD, 3 USDJPY; D1 excluded). Evaluated under strict tripartite family separation:
  - **Family A (Confirmatory Volatility & Breakout, $M=70$)**: Step-down Holm-Bonferroni FWER control at $\alpha=0.01$. Verified 19/70 significant units (14/14 H1 session volatility rank heterogeneity; 5/14 Gold-specific H4 Asian breakout frequency).
  - **Family B (Directional Session Transitions, $M=42$)**: Benjamini-Hochberg FDR control at $q^*=0.05$ across 42 transition units. 0/42 units were statistically significant.
  - **Family C (Exploratory Sensitivity)**: Multi-horizon (1h, 4h) PBER and boundary perturbation analysis under strict descriptive governance ($p$-values excluded).
- **Scientific Qualifications**: Failure to reject directional independence in Family B does not prove the Random Walk Hypothesis, the Efficient Market Hypothesis (EMH), or the absence of nonlinear structure. ATHENA strictly disclaims trading alpha or profitability claims.

### R002 — Intraday Session Volatility Hierarchy & Multi-Resolution Analysis
- **Research Question**: *"Does normalized session volatility follow an invariant ranking (London > New York > Asian) across asset classes, and does this effect persist across candle aggregation resolutions and historical eras?"*
- **Status**: **COMPLETE** — Scientifically closed under independent forensic audit ([`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`](docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md)) with verdict **`PASS WITH SCIENTIFIC QUALIFICATIONS`**.
- **Scope & Methodology**: Executed in Mode B across 14 registered institutional Parquet datasets (11 primary confirmatory across 1m, 5m, 15m, 1h; 3 secondary 4H exploratory).
  - **Primary Confirmatory Family ($M=33$)**: Step-down Holm-Bonferroni FWER adjustment at $\alpha=0.01$. 22/33 tests rejected the null hypothesis (11/11 London > Asian, 9/11 NY > Asian, 6/11 London vs NY).
  - **Robustness Gates**: Gate 1 (4/4 symbol concordance), Gate 3 (50/50 chronological split), and Gate 4 (Lag-1 ATR daily regime terciles) passed.
- **Scientific Qualifications**: Gate 2 is formally reclassified from an empirical test of physical "timeframe scale invariance" to a non-independent computational diagnostic of extremum consistency under candle discretization (session extrema over fixed 8-hour windows are mathematically invariant under aggregation when data is complete). 4H findings are directionally consistent secondary exploratory evidence. No claims of alpha or market prediction are made.

For detailed audit dossiers, see:
- [`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`](docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md) & [`docs/research/R001_FINAL_SCIENTIFIC_SUMMARY.md`](docs/research/R001_FINAL_SCIENTIFIC_SUMMARY.md)
- [`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`](docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md) & [`docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md`](docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md)

---

## Data & Dataset Corpus

ATHENA operates on an empirical MetaTrader 5 (MT5) historical corpus covering major currency pairs and spot Gold.

### Target Quantitative Research Corpus Matrix (24 Cells)
The research corpus defines a 24-cell matrix across 4 symbols and 6 canonical timeframes, formally registered in `datasets/registry/registry.json` via `CorpusManifest`:

| Symbol | M1 | M5 | M15 | H1 | H4 | D1 | Available / Intended |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **XAUUSD** | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | 6 / 6 |
| **EURUSD** | AVAILABLE | AVAILABLE | UNAVAILABLE | UNAVAILABLE | UNAVAILABLE | AVAILABLE | 3 / 6 |
| **GBPUSD** | UNAVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | 5 / 6 |
| **USDJPY** | UNAVAILABLE | UNAVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | AVAILABLE | 4 / 6 |
| **Total** | 2 / 4 | 3 / 4 | 3 / 4 | 3 / 4 | 3 / 4 | 4 / 4 | **18 / 24** |

- **Available Combinations (18 / 24)**: Backed by validated, immutable ZSTD Parquet tables and cryptographic SHA-256 checksums (`research_eligible: true`, ~5.8M rows total).
- **Unavailable Combinations (6 / 24)**: Explicitly marked `SOURCE_EXPORT_MISSING` (`research_eligible: false`). These represent unpopulated broker exports (ENG-35) and are not software defects.
- **Fail-Closed Research Safety Firewall**: `ResearchExecutionEngine` enforces `DatasetService.validate_for_research()`, immediately failing closed (`ResearchJobStatus.FAILED`) if an experiment targets an unavailable or zero-byte dataset, preventing empty statistics or silent proxy substitutions.
- **Data Invariants**: Raw CSV data is authoritative and immutable; synthetic data is strictly restricted to automated unit tests. Zero synthetic or surrogate data is ever used in research.

---

## Architecture

ATHENA is built on a **9-Level Layered Architecture** with strict single-direction dependency flow and zero circular imports. Components register dynamically via decorators, ensuring `PipelineRunner` never hardcodes specific strategies or features.

```mermaid
flowchart TB
    subgraph UI ["User Interface & Visualizer Layer"]
        FE["FastAPI Workspace Web UI"]
        KGUI["Interactive SVG Knowledge Graph (graph.js)"]
    end

    subgraph API ["Workspace REST & Control Layer (Level 8)"]
        WS["FastAPI Server (athena.workspace.server)"]
        Director["Director Service (Approval & Dispatch Bridge)"]
    end

    subgraph CoreEngine ["Scientific Execution & Validation Layer (Level 5-7)"]
        Runner["PipelineRunner / CampaignEngine"]
        Sim["Simulation & Drag Engine"]
        Val["Validation Engine (PSR, DSR, CPCV, Monte Carlo)"]
    end

    subgraph Intelligence ["Research & AI Scientist Subsystem"]
        Scientist["Scientist Engine (Grounded Reasoning)"]
        LLM["NVIDIA NIM Provider / Deterministic Fallback"]
        KG["Knowledge Graph Engine (athena.knowledge)"]
    end

    subgraph Storage ["Persistent Data & Storage Layer (Level 1-3)"]
        Registry["Dataset Registry & Artifact Catalog"]
        Parquet["Parquet Data Store (D:/Athena/data)"]
        Artifacts["Campaign Artifacts & Reports (D:/Athena/artifacts)"]
    end

    UI --> WS
    WS --> Director
    WS --> Runner
    Director --> Scientist
    Scientist --> LLM
    Scientist --> KG
    Runner --> Sim
    Runner --> Val
    Runner --> Registry
    Registry --> Parquet
    Registry --> Artifacts
```

---

## Technology Stack

| Component Layer | Technology | Specification / Version |
| :--- | :--- | :--- |
| **Language** | Python | `>=3.11, <3.15` (Verified target: Python 3.12) |
| **Web / Workspace REST** | FastAPI / Uvicorn | `fastapi >=0.110.0`, `uvicorn >=0.28.0` |
| **Schema Validation** | Pydantic | `pydantic >=2.7.0, <3.0.0` (Pydantic v2) |
| **Columnar Data Storage** | PyArrow / Pandas | `pyarrow >=15.0.0`, `pandas >=2.2.0` |
| **Scientific Computation** | NumPy / SciPy | `numpy >=1.26.0`, `scipy >=1.12.0` |
| **Test Framework** | pytest / Hypothesis | `pytest >=8.0.0`, `hypothesis >=6.100.0` |
| **Type Checking** | mypy | `mypy >=1.9.0` (`--strict` mode enforced) |
| **Code Quality / Linting** | Ruff | `ruff >=0.4.0` (target `py311`) |
| **LLM Provider** | NVIDIA NIM API | Provider-neutral HTTP client (`NVIDIAProvider`) |

---

## Repository Structure

```text
src/athena/
├── campaign/       # Multi-experiment campaign orchestration & lifecycle
├── catalog/        # Experiment catalog & metadata persistence
├── cli.py          # Command-line interface entry points
├── config/         # Pydantic configuration schemas & experiment configs
├── core/           # Core primitives, exceptions, & registry decorators
├── data/           # Market candle data structures & sanitization
├── datasets/       # Dataset management, Parquet conversion, SHA256 contracts
├── director/       # Human approval gates, proposals, & campaign dispatch bridge
├── features/       # Zero-leakage feature engineering pipeline & transformers
├── intelligence/   # Research intelligence, leaderboard, sensitivity analysis
├── knowledge/      # Knowledge graph nodes, edges, contradiction engine & UI
├── models/         # Canonical domain models (Trade, Signal, Experiment)
├── optimization/   # Parameter grid/random search generators
├── orchestrator.py # Multi-experiment grid execution orchestrator
├── reporting/      # Markdown & HTML tearsheet generator
├── research/       # R001 session structure, hypotheses engines, stats
├── runner.py       # PipelineRunner execution engine
├── scientist/      # Evidence bundles, citation validator, LLM & fallback engines
├── simulation/     # Execution drag, slippage, & transaction cost simulator
├── storage/        # File storage & Parquet artifact manager
├── strategy/       # Strategy SDK & signal generator base classes
├── validation/     # PSR, DSR, CPCV, Walk-Forward, Monte Carlo validators
└── workspace/      # FastAPI REST server, Web UI static assets, WebSocket manager
```

---

## Quick Start

### Local Setup & Environment (Windows Host)

Clone the repository and initialize the Python 3.12 virtual environment:

```powershell
# Navigate to workspace
cd D:\Athena

# Run full automated test suite (740 passed)
D:\Athena\.venv312\Scripts\python.exe -m pytest

# Run strict type check (0 errors across 224 files)
D:\Athena\.venv312\Scripts\python.exe -m mypy src --strict

# Run linter
D:\Athena\.venv312\Scripts\python.exe -m ruff check .

# Execute parameter sweep orchestration (ENG-11)
D:\Athena\.venv312\Scripts\python.exe -m athena.cli sweep --config configs/sweeps/example_sweep.yaml

# Launch FastAPI Workspace Server (Loopback 127.0.0.1:8000)
D:\Athena\.venv312\Scripts\python.exe -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```

> [!NOTE]
> Binding to loopback `127.0.0.1:8000` is intentional for secure private deployment tunneled through `cloudflared`.

---

## Testing & Quality

ATHENA enforces strict quality gates across all commits. Code changes must pass unit testing, strict type checking, and linting before merge.

- **Pytest Suite**: **740 passed**, 2 deselected, 2 warnings (100% pass rate)
- **Research Program Tests**: **155 research tests passed** covering data contracts, statistical reference cases, session builders, bootstrap estimators, and hypothesis engines.
- **Mypy Type Coverage**: **0 errors across 224 source files** (`mypy --strict src/athena`).
- **Ruff Lint Coverage**: **0 errors** (`ruff check .`).

```powershell
# Execute full quality gate pipeline
.venv312\Scripts\python.exe -m pytest
.venv312\Scripts\python.exe -m mypy --strict src/athena
.venv312\Scripts\python.exe -m ruff check .
```

---

## Deployment Model

ATHENA is deployed on private host infrastructure backed by Cloudflare Tunnel (`cloudflared`) and Cloudflare Access (Zero Trust SSO).

```text
[ Windows Host Hardware (D:\Athena) ]
                │
   Uvicorn / FastAPI Server
     (Bound to 127.0.0.1:8000)
                │
     Cloudflare Tunnel (cloudflared)
                │
   Cloudflare Access (Zero Trust SSO)
                │
  [ Authorized Researcher Browser ]
```

> [!IMPORTANT]
> **Deployment Architecture Note**: ATHENA runs natively in Python on private host compute. Cloudflare provides encrypted ingress and Zero Trust SSO authentication only. Cloudflare Workers/Pages are **not** used to run the Python scientific compute engine.

---

## Security & Safety Boundaries

- **Secret Safety**: Secrets (such as `NVIDIA_API_KEY`) reside strictly in host process environment variables (`.env`) and are excluded from git repository history (`.gitignore`).
- **Network Isolation**: The FastAPI server binds exclusively to local loopback (`127.0.0.1:8000`), preventing unauthenticated local area network exposure.
- **Execution Boundaries**: ATHENA contains zero live trading code, zero order routing routines, and zero broker API credentials.

---

## Project Status

| Subsystem / Feature | Status | Notes |
| :--- | :---: | :--- |
| **Core Architecture** | **COMPLETE** | 9-Level layered design, Pydantic v2 configuration schemas |
| **Dataset Platform** | **COMPLETE** | 18 MT5 datasets imported, SHA256 checksums, formal 24-cell matrix |
| **Experiment Platform** | **COMPLETE** | PipelineRunner, feature engineering, zero-leakage verification |
| **Statistical Validation** | **COMPLETE** | PSR, DSR, CPCV, Walk-Forward, Monte Carlo engines |
| **Sweep Orchestrator** | **COMPLETE** | Multi-experiment sweep engine (`athena.orchestration`), atomic checkpointing, DSR multi-testing penalty (ENG-11) |
| **Diagnostic Visualizer** | **COMPLETE** | Pure-Python vector SVG visualizer emitting 10 diagnostic charts, min-max decimation, sweep tearsheets (ENG-12) |
| **Campaign Manager** | **COMPLETE** | Multi-experiment grid search, atomic persistence |
| **Knowledge Graph** | **COMPLETE** | Invariant provenance tracking, SVG visualizer UI (`graph.js`) |
| **Scientist Integration** | **COMPLETE** | Grounded `EvidenceBundle`, Citation Validator, NVIDIA NIM provider |
| **Autonomous Research Loop** | **COMPLETE** | Human-gated proposal-to-campaign dispatch bridge |
| **Private Host Deployment** | **COMPLETE** | Uvicorn on 127.0.0.1:8000, Cloudflare Zero Trust |
| **Backup & Recovery** | **COMPLETE** | Local 2-phase atomic staging PowerShell backup engine with disk safeguards and secondary offsite replication (ENG-31) |
| **Research Program (R001)** | **COMPLETE** | Market Session Structure (PASS WITH SCIENTIFIC QUALIFICATIONS) |
| **Research Program (R002)** | **COMPLETE** | Session Volatility Hierarchy & Scale Invariance (PASS WITH SCIENTIFIC QUALIFICATIONS) |

---

## Versioning

ATHENA operates under **Model A (Dual Version Semantics)** ratified in [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md) (DL-0036) and [`docs/V1_1_VERSION_GOVERNANCE.md`](docs/V1_1_VERSION_GOVERNANCE.md):

- **Platform Releases**: Tracked via Git milestone tags (`v1.x`, currently `v1.0.0`).
- **Package / Architecture Generation**: Tracked in `pyproject.toml` and package metadata (`2.0.0`, representing the ATHENA v2 architecture generation).

| Surface | Identifier | Meaning |
| :--- | :---: | :--- |
| **Platform Release** | `v1.0.0` | First production milestone release of the complete research laboratory. |
| **Package / Architecture** | `2.0.0` | ATHENA v2 modular 9-level layered architecture generation. |

All internal surfaces (FastAPI metadata, `/api/v1/health` endpoint, Workspace UI header badge, disaster recovery manifests, and reporting provenance) reflect the codebase architecture generation (`2.0.0`).

---

## Roadmap

1. **Production Platform Release**: Officially completed and ratified under immutable release tag `v1.0.0` (`TASK-06`).
2. **Institutional Data Feed Acquisition**: Acquire genuine MT5 broker exports for the 6 unavailable combinations (`EURUSD` 15m/1h/4h, `GBPUSD` 1m, `USDJPY` 1m/5m) under ENG-35.
3. **Offsite Secondary Backup Replication**: Completed and verified via native PowerShell secondary replication engine under ENG-31.
4. **Remote Access Middleware Hardening**: Implement rate limiting and Cloudflare Access JWT header validation under ENG-32.
5. **Scale-Dependent Volatility Estimator**: Build continuous sampling estimators (realized variance, signature plots) to complement fixed-window extremum diagnostics under ENG-34.
6. **Post-v1.0 Documentation Synchronization**: Synchronize core architecture and API reference documentation with completed post-v1.0 engines under ENG-36.

---

## Engineering Governance

ATHENA software engineering follows a mandatory 14-step governance cycle:

$$\text{Analysis} \longrightarrow \text{Plan} \longrightarrow \text{Approval} \longrightarrow \text{Implementation} \longrightarrow \text{Tests} \longrightarrow \text{Mypy} \longrightarrow \text{Ruff} \longrightarrow \text{Docs} \longrightarrow \text{Tech Debt} \longrightarrow \text{Decision Log} \longrightarrow \text{Changelog} \longrightarrow \text{Commit} \longrightarrow \text{Push} \longrightarrow \text{Clean Tree}$$

Scientific research specifications and system architecture designs are formally reviewed, frozen, and audited prior to implementation.

---

## Key Documentation

### System & Architecture Specifications
- [`docs/Architecture_Baseline_v0.1.0.md`](docs/Architecture_Baseline_v0.1.0.md) — System Architecture Baseline Specification
- [`docs/01_Constitution.md`](docs/01_Constitution.md) — Core Engineering Directives & Non-Negotiable Rules
- [`docs/02_Architecture.md`](docs/02_Architecture.md) — 9-Level Layered System Architecture Specifications

### Research Programs
- [`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`](docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md) — R001 Post-Execution Forensic Audit
- [`docs/research/R001_FINAL_SCIENTIFIC_SUMMARY.md`](docs/research/R001_FINAL_SCIENTIFIC_SUMMARY.md) — R001 Final Scientific Summary
- [`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`](docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md) — R002 Post-Execution Forensic Audit
- [`docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md`](docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md) — R002 Final Scientific Summary

### Operations & Deployment
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Private Host Deployment Guide
- [`docs/BACKUP_RECOVERY.md`](docs/BACKUP_RECOVERY.md) — Disaster Recovery & Backup Architecture
- [`docs/DEPENDENCY_POLICY.md`](docs/DEPENDENCY_POLICY.md) — Python Dependency Management Policy

### Audit & Governance Logs
- [`CHANGELOG.md`](CHANGELOG.md) — Complete Project Version History
- [`TECHNICAL_DEBT.md`](TECHNICAL_DEBT.md) — Technical Debt & Audit Registry
- [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md) — Architectural Decision Log
- [`docs/FINAL_INTEGRATION_MATURITY_AUDIT.md`](docs/FINAL_INTEGRATION_MATURITY_AUDIT.md) — Final Integration & Maturity Audit Report

---

## Current Limitations

- **Corpus Availability**: 18 out of 24 target MT5 combinations are currently registered and research-eligible; 6 combinations await institutional broker export acquisition ([`TECHNICAL_DEBT.md`](TECHNICAL_DEBT.md) ENG-35).
- **Offsite Disaster Recovery**: Primary local backup engine targets `D:\Athena_Backups\`; secondary offsite replication engine (`scripts/replicate_athena_backup.ps1`) is operational and requires external secondary storage media mounting when executed (ENG-31).
- **Hardware Resources**: Host environment operates within modest workstation compute allocations.
- **WARP Remote Access Verification**: Client-side Cloudflare WARP network testing remains pending final remote device verification.

---

## License

This project is licensed under the [MIT License](LICENSE).
