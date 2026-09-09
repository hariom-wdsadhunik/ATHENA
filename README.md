# ATHENA

> **ATHENA is a research-first quantitative experimentation platform designed for systematically testing market-structure hypotheses on historical market data.**

[![CI Build](https://github.com/ATHENA-Research-Lab/ATHENA/actions/workflows/ci.yml/badge.svg)](https://github.com/ATHENA-Research-Lab/ATHENA/actions)
![Version](https://img.shields.io/badge/version-v2.0.0-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg)
![Architecture](https://img.shields.io/badge/architecture-9--Level%20Layered-orange.svg)
![Status](https://img.shields.io/badge/status-Phase%202%20Implemented-success.svg)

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
| **Dataset Management** | **COMPLETE** | Immutable MT5 raw data ingestion, Parquet conversion, SHA256 identity verification. |
| **Experiment Execution** | **COMPLETE** | Dynamic component registration, zero-leakage feature pipeline audits, trade simulation. |
| **Statistical Validation** | **COMPLETE** | Probabilistic Sharpe Ratio (PSR), Deflated Sharpe Ratio (DSR), CPCV, Walk-Forward, Monte Carlo. |
| **Campaign Manager** | **COMPLETE** | Multi-experiment grid/random search orchestration with atomic state persistence. |
| **Knowledge Graph** | **COMPLETE** | Research provenance graph indexing, contradiction engine, SVG interactive visualizer. |
| **Scientist / LLM Integration** | **COMPLETE** | Grounded `EvidenceBundle`, offline `CitationValidator`, NVIDIA NIM provider, deterministic fallback. |
| **Autonomous Research Loop** | **COMPLETE** | Human-gated proposal-to-campaign dispatch bridge with strict authorization boundaries. |
| **Private Host Deployment** | **COMPLETE** | FastAPI server bound to loopback `127.0.0.1:8000`, Cloudflare Tunnel & Zero Trust SSO ingress. |
| **Backup & Recovery System** | **COMPLETE** | Local 2-phase atomic staging PowerShell backup engine (`D:\Athena_Backups\`). |
| **Research Program (R001)** | **IN PROGRESS** | Phase 1 Complete; Phase 2 Implemented (Awaiting Approval); Phase 3–9 Frozen. |

---

## Scientific Integrity

Scientific integrity is the core foundational principle of ATHENA. Every component is engineered to prevent self-deception, backtest overfitting, look-ahead bias, and false discovery.

- **Empirical Data Only**: Production research conclusions must come from validated, registered empirical market datasets. Synthetic data is strictly restricted to software unit tests.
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

## Current Research Program — R001

### R001 — Market Session Structure
- **Research Question**: *"Do FX and Gold exhibit statistically significant differences in intraday market behavior across Asian, London, and New York sessions, and are those differences robust across symbols and timeframes?"*

```text
R001 Phase Status Breakdown:
--------------------------------------------------------------------------------
Phase 1: Session Representation & Completeness Firewall ---> COMPLETE
Phase 2: H1/H2 Statistical Engine --------------------------> IMPLEMENTED (Awaiting Human Approval)
Phase 3: H3 Directional Persistence Engine -----------------> FROZEN
Phase 4: H4 Range Expansion Engine -------------------------> FROZEN
Phase 5: H5 Asian Range Breakout Engine --------------------> FROZEN
Phase 6: Block Bootstrap & BCa Confidence Intervals --------> FROZEN
Phase 7: Multiple-Testing & Robustness Engine --------------> FROZEN
Phase 8: R001 Execution & Corpus Runner --------------------> FROZEN
Phase 9: R001 Synthesis & Final Scientific Report ----------> FROZEN
```

### High-Level $H_1$ / $H_2$ Design
- **$H_1$ (Session Volatility)**: Tests whether session volatility differs significantly across Asian, London, and New York sessions.
  $$\text{NSR}_{s,i} = \frac{\text{High}_{s,i} - \text{Low}_{s,i}}{\text{Open}_{s,i}}$$
  Evaluated across matched trading-day blocks using Kendall's W concordance, Friedman rank-sum ANOVA, and Holm-Bonferroni adjusted paired Wilcoxon signed-rank tests.
- **$H_2$ (Directional Behavior)**: Tests intraday session directional efficiency using the Session Directional Efficiency Ratio ($\text{SDER}$).
  $$\text{SDER}_{s,i} = \frac{|\text{Close}_{s,i} - \text{Open}_{s,i}|}{\text{High}_{s,i} - \text{Low}_{s,i}}$$

For detailed scientific specifications and execution implementation plans, see:
- [`docs/research/R001_MARKET_SESSION_STRUCTURE.md`](docs/research/R001_MARKET_SESSION_STRUCTURE.md)
- [`docs/research/R001_EXECUTION_IMPLEMENTATION_PLAN.md`](docs/research/R001_EXECUTION_IMPLEMENTATION_PLAN.md)
- [`docs/research/R001_EXECUTION_READINESS_AUDIT.md`](docs/research/R001_EXECUTION_READINESS_AUDIT.md)

---

## Data & Dataset Corpus

ATHENA operates on an empirical MetaTrader 5 (MT5) historical corpus covering major currency pairs and spot Gold.

- **Registered Corpus**: 18 out of 24 target datasets imported, validated, and registered.
- **Symbols**: `XAUUSD` (Gold), `EURUSD`, `GBPUSD`, `USDJPY`
- **Timeframes**: `M1`, `M5`, `M15`, `H1`, `H4` (`D1` excluded from intraday session inference)
- **Data Invariants**:
  - Raw CSV data is authoritative and immutable.
  - Processed `.parquet` files are derived columnar stores verified by SHA256 hashes.
  - Synthetic datasets are restricted exclusively to automated software unit testing.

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

# Run full automated test suite (541 passed)
D:\Athena\.venv312\Scripts\python.exe -m pytest

# Run strict type check (0 errors across 201 files)
D:\Athena\.venv312\Scripts\python.exe -m mypy src --strict

# Run linter
D:\Athena\.venv312\Scripts\python.exe -m ruff check .

# Launch FastAPI Workspace Server (Loopback 127.0.0.1:8000)
D:\Athena\.venv312\Scripts\python.exe -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```

> [!NOTE]
> Binding to loopback `127.0.0.1:8000` is intentional for secure private deployment tunneled through `cloudflared`.

---

## Testing & Quality

ATHENA enforces strict quality gates across all commits. Code changes must pass unit testing, strict type checking, and linting before merge.

- **Pytest Suite**: **541 passed**, 1 deselected, 2 warnings (100% pass rate)
- **R001 Research Tests**: **47 research tests passed** covering data contracts, statistical reference cases, session builders, and hypothesis engines.
- **Mypy Type Coverage**: **0 errors across 201 source files** (`mypy src --strict`).
- **Ruff Lint Coverage**: **0 errors** (`ruff check .`).

```powershell
# Execute full quality gate pipeline
.venv312\Scripts\python.exe -m pytest
.venv312\Scripts\python.exe -m mypy src --strict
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
| **Dataset Platform** | **COMPLETE** | 18 MT5 datasets imported, SHA256 checksum contracts |
| **Experiment Platform** | **COMPLETE** | PipelineRunner, feature engineering, zero-leakage verification |
| **Statistical Validation** | **COMPLETE** | PSR, DSR, CPCV, Walk-Forward, Monte Carlo engines |
| **Campaign Manager** | **COMPLETE** | Multi-experiment grid search, atomic persistence |
| **Knowledge Graph** | **COMPLETE** | Invariant provenance tracking, SVG visualizer UI (`graph.js`) |
| **Scientist Integration** | **COMPLETE** | Grounded `EvidenceBundle`, Citation Validator, NVIDIA NIM provider |
| **Autonomous Research Loop** | **COMPLETE** | Human-gated proposal-to-campaign dispatch bridge |
| **Private Host Deployment** | **COMPLETE** | Uvicorn on 127.0.0.1:8000, Cloudflare Zero Trust |
| **Backup & Recovery** | **COMPLETE** | Local 2-phase atomic staging PowerShell backup engine |
| **R001 Phase 1** | **COMPLETE** | Session representation & completeness firewall |
| **R001 Phase 2** | **IMPLEMENTED** | $H_1$/$H_2$ Statistical Engine (Awaiting Human Approval) |
| **R001 Phase 3–9** | **FROZEN** | Frozen pending Phase 2 sign-off |

---

## Roadmap

1. **R001 Phase 2 Approval**: Obtain final human sign-off for the frozen $H_1$/$H_2$ statistical engine.
2. **$H_3$/$H_4$ Statistical Engine**: Implement directional persistence and range expansion modules.
3. **$H_5$ Asian Range Breakout Engine**: Build completed Asian range breakout classification engine.
4. **Trading-Day Block Bootstrap**: Implement block return resampling with BCa confidence intervals.
5. **Multiple-Testing & Robustness Matrix**: Apply cross-asset and multi-timeframe robustness evaluations.
6. **R001 Corpus Execution**: Run inferential execution across the complete 18-dataset MT5 corpus.
7. **R001 Final Report**: Publish complete scientific findings and research conclusions.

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

### Research Program R001
- [`docs/research/R001_MARKET_SESSION_STRUCTURE.md`](docs/research/R001_MARKET_SESSION_STRUCTURE.md) — Frozen Scientific Specification
- [`docs/research/R001_EXECUTION_IMPLEMENTATION_PLAN.md`](docs/research/R001_EXECUTION_IMPLEMENTATION_PLAN.md) — Execution Adapter Implementation Plan
- [`docs/research/R001_EXECUTION_READINESS_AUDIT.md`](docs/research/R001_EXECUTION_READINESS_AUDIT.md) — Execution Readiness Audit

### Operations & Deployment
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Private Host Deployment Guide
- [`docs/BACKUP_RECOVERY.md`](docs/BACKUP_RECOVERY.md) — Disaster Recovery & Backup Architecture
- [`docs/DEPENDENCY_POLICY.md`](docs/DEPENDENCY_POLICY.md) — Python Dependency Management Policy

### Audit & Governance Logs
- [`CHANGELOG.md`](CHANGELOG.md) — Complete Project Version History
- [`TECHNICAL_DEBT.md`](TECHNICAL_DEBT.md) — Technical Debt & Audit Registry
- [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md) — Architectural Decision Log

---

## Current Limitations

- **Corpus Completeness**: 18 out of 24 target MT5 datasets are currently registered; 6 target datasets await acquisition.
- **Offsite Disaster Recovery**: Backup engine currently targets local `D:\Athena_Backups\`; automated offsite USB/cloud replication is logged as an open item ([`TECHNICAL_DEBT.md`](TECHNICAL_DEBT.md) ENG-31).
- **Hardware Resources**: Host environment operates within modest workstation compute allocations.
- **WARP Remote Access Verification**: Client-side Cloudflare WARP network testing remains pending final remote device verification.
- **R001 Empirical Findings**: Final inferential research conclusions have not yet been produced, pending human approval of Phase 2.

---

## License

This project is licensed under the [MIT License](LICENSE).
