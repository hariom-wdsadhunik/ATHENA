# ATHENA User & Operator Manual

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Owner, Operator, and Quantitative Researcher)  
**System Version:** ATHENA v2.0.0 (Core Engine Immutable at Release Tag `v1.0.0`)  
**Repository Location:** `D:\Athena`  
**Operational Mode:** 100% Offline Scientific Quantitative Research & Statistical Falsification  

---

## Table of Contents
1. [What ATHENA Is](#1-what-athena-is)
2. [ATHENA at a Glance](#2-athena-at-a-glance)
3. [Mental Model](#3-mental-model)
4. [How ATHENA Works End-to-End](#4-how-athena-works-end-to-end)
5. [Starting ATHENA](#5-starting-athena)
6. [ATHENA UI Guide](#6-athena-ui-guide)
7. [Dataset System](#7-dataset-system)
8. [Dataset IDs and Registry](#8-dataset-ids-and-registry)
9. [Features](#9-features)
10. [Strategies](#10-strategies)
11. [Experiments](#11-experiments)
12. [Campaigns](#12-campaigns)
13. [Autonomous Research Loop](#13-autonomous-research-loop)
14. [AI Scientist](#14-ai-scientist)
15. [Research Director](#15-research-director)
16. [Human Approval](#16-human-approval)
17. [Knowledge Graph](#17-knowledge-graph)
18. [Reporting](#18-reporting)
19. [Statistical Research Concepts Used by ATHENA](#19-statistical-research-concepts-used-by-athena)
20. [R001 — Market Session Structure Research Program](#20-r001--market-session-structure-research-program)
21. [R002 — Intraday Session Volatility Hierarchy Program](#21-r002--intraday-session-volatility-hierarchy-program)
22. [Research Integrity & Scientific Protections](#22-research-integrity--scientific-protections)
23. [How to Research a New Strategy](#23-how-to-research-a-new-strategy)
24. [How to Add a New Strategy](#24-how-to-add-a-new-strategy)
25. [How to Add a New Feature](#25-how-to-add-a-new-feature)
26. [How to Add a New Dataset](#26-how-to-add-a-new-dataset)
27. [How to Read an Experiment Result](#27-how-to-read-an-experiment-result)
28. [Troubleshooting Guide](#28-troubleshooting-guide)
29. [Backup and Disaster Recovery](#29-backup-and-disaster-recovery)
30. [Security & Access Control](#30-security--access-control)
31. [Deployment Architecture](#31-deployment-architecture)
32. [Development & Engineering Workflow](#32-development--engineering-workflow)
33: [Testing & Verification Architecture](#33-testing--verification-architecture)
34. [Important Files and Directories](#34-important-files-and-directories)
35. [Configuration Reference](#35-configuration-reference)
36. [Glossary](#36-glossary)
37. ["I Just Opened ATHENA — What Do I Do?"](#37-i-just-opened-athena--what-do-i-do)
38. ["I Want to Research a Strategy — What Do I Do?"](#38-i-want-to-research-a-strategy--what-do-i-do)
39. ["I Want to Modify ATHENA — What Do I Do?"](#39-i-want-to-modify-athena--what-do-i-do)
40. ["NEVER DO THIS" (Cardinal Invariants)](#40-never-do-this-cardinal-invariants)

---

## Dedicated Deep-Dive Guides

For in-depth operational and technical specifications beyond this master manual, refer to the dedicated specialist guides:

- **[System Architecture Guide](file:///D:/Athena/docs/ATHENA_ARCHITECTURE_GUIDE.md)**: Detailed layered design, EventBus, and deployment topologies.
- **[Quantitative Research Guide](file:///D:/Athena/docs/ATHENA_RESEARCH_GUIDE.md)**: Scientific falsification protocol, multiple testing control (DSR), and frozen research (R001/R002).
- **[Operations & Disaster Recovery Guide](file:///D:/Athena/docs/ATHENA_OPERATIONS_GUIDE.md)**: Daily routines, server management, Task Scheduler, and two-tier backup workflows.
- **[Dataset Management Guide](file:///D:/Athena/docs/ATHENA_DATASET_GUIDE.md)**: Ingestion pipeline, 24/24 MT5 corpus, validation rules, and Parquet storage.
- **[Experiment Execution Guide](file:///D:/Athena/docs/ATHENA_EXPERIMENT_GUIDE.md)**: YAML schemas, CLI commands, sweep orchestration (ENG-11), and artifact verification.
- **[AI Research Scientist Guide](file:///D:/Athena/docs/ATHENA_SCIENTIST_GUIDE.md)**: Zero-hallucination citation engine, Director interaction, and NVIDIA/deterministic models.
- **[Reporting & Visualization Guide](file:///D:/Athena/docs/ATHENA_REPORTING_GUIDE.md)**: HTML tearsheets, SVG visualizer (ENG-12), and comprehensive metric interpretation.
- **[Troubleshooting Manual](file:///D:/Athena/docs/ATHENA_TROUBLESHOOTING.md)**: Master diagnostic matrix and safe resolution procedures.
- **[Operator Cheat Sheet](file:///D:/Athena/docs/ATHENA_CHEAT_SHEET.md)**: Quick-reference card with essential commands and golden invariants.

---

## 1. What ATHENA Is

### Plain English Definition
ATHENA is a private, offline scientific laboratory for financial markets. It is not an automated trading bot that places orders with a broker. Rather, ATHENA is like an aerospace wind tunnel or a pharmaceutical trial platform for quantitative hypotheses:
- You give it authentic historical market records (from MetaTrader 5 or institutional sources).
- You define a mathematical feature (e.g., fractional differentiation, session volatility).
- You define a trading rule or hypothesis.
- ATHENA subjects that hypothesis to grueling statistical verification, measuring whether your idea has genuine statistical edge or is merely a product of random noise, data snooping, and curve fitting.

ATHENA exists to tell you the truth about your trading ideas before you risk capital.

### Technical Definition
ATHENA is an event-driven, columnar quantitative research and experimentation engine built with Python 3.12, PyArrow, NumPy, SciPy, and FastAPI. It integrates:
1. **A Data Ingestion & Sanitization Engine** with strict nanosecond-to-millisecond timestamp ordering, schema validation, zero-leakage transforms, and SHA-256 fingerprinting.
2. **A Dynamic Signal & Simulation Layer** modeling linear slippage, tiered exchange fees, and deterministic capital accounting.
3. **Level 6 Statistical Falsification Suite** implementing Deflated Sharpe Ratio (DSR), Probabilistic Sharpe Ratio (PSR), Combinatorial Purged Cross-Validation (CPCV), Stationary Block Bootstrap, and Walk-Forward optimization.
4. **An Autonomous Research Loop** coupling an LLM-powered Research Scientist (`athena.scientist`) with an Autonomous Research Director (`athena.director`), governed by an explicit Human-in-the-Loop approval gate.

### What ATHENA Is NOT Designed To Do
- **ATHENA DOES NOT EXECUTE LIVE TRADES.** There are no broker API keys, no FIX engine connectors, and no order routing gateways.
- **ATHENA DOES NOT USE SYNTHETIC DATA FOR PRODUCTION RESEARCH.** All research decisions rely strictly on empirical, validated historical records.
- **ATHENA DOES NOT OPTIMIZE FOR VANITY METRICS.** A high backtest Sharpe ratio without Deflated Sharpe adjustment is treated by ATHENA as an automatic statistical failure.

---

## 2. ATHENA at a Glance

```mermaid
flowchart TD
    User([Operator: Hari Om]) -->|Browser / CLI| UI["ATHENA UI / FastAPI (127.0.0.1:8000)"]
    
    subgraph Governance ["Governance & Guidance Layer"]
        Director["Autonomous Research Director (ENG-20)"]
        Scientist["AI Research Scientist (ENG-19)"]
        KG["Research Knowledge Graph (ENG-18)"]
        Gate{{"Human Approval Gate"}}
    end

    subgraph Orchestration ["Orchestration & Campaign Layer"]
        CampaignEngine["Campaign Engine (ENG-17)"]
        SweepOrchestrator["Sweep Orchestrator (ENG-11)"]
        Ledger[("Campaign Ledger")]
    end

    subgraph CoreExecution ["Research Execution Pipeline (runner.py)"]
        PipelineRunner["PipelineRunner"]
        DataLayer["Data Ingestion & Cleaning"]
        FeatureEngine["Feature Pipeline (Zero Leakage)"]
        StrategySDK["Strategy Signal Generator"]
        Simulator["Execution Simulator (Fees & Slippage)"]
        Validator["Statistical Validator (DSR / CPCV / WF)"]
    end

    subgraph DataStorage ["Data & Artifact Layer"]
        DatasetRegistry[("Dataset Registry (24 Canonical MT5)")]
        ParquetStorage[("Parquet Market Storage")]
        ArtifactStore[("Artifact Repository (SHA-256 Verified)")]
        ReportEngine["Report Generator (HTML / JSON / MD)"]
    end

    UI --> Director
    UI --> CampaignEngine
    UI --> PipelineRunner
    
    Director <--> Scientist
    Scientist --> KG
    Director --> Gate
    Gate -->|Sign-off Token| CampaignEngine
    
    CampaignEngine --> PipelineRunner
    SweepOrchestrator --> PipelineRunner
    CampaignEngine <--> Ledger
    
    PipelineRunner --> DataLayer
    DataLayer --> FeatureEngine
    FeatureEngine --> StrategySDK
    StrategySDK --> Simulator
    Simulator --> Validator
    
    DataLayer <--> DatasetRegistry
    DataLayer <--> ParquetStorage
    Validator --> ArtifactStore
    Simulator --> ArtifactStore
    ArtifactStore --> ReportEngine
    ArtifactStore --> KG
```

---

## 3. Mental Model

| Concept | What It Means | Why It Exists | Concrete Example | Code Location |
|---|---|---|---|---|
| **Dataset** | Immutable historical price & volume records (OHLCV) stored as Parquet. | Prevents corrupted, missing, or lookahead-biased market inputs. | `DS_000001` (XAUUSD 1M, 3.48M bars). | `src/athena/datasets/`, `src/athena/data/` |
| **Feature** | Mathematical transformation of historical prices computed causally. | Quantifies market structure without forward-looking bias. | `ATRFeatureTransformer(period=14)`. | `src/athena/features/` |
| **Strategy** | Deterministic algorithm converting features into discrete signals (-1, 0, +1). | Encapsulates trading hypothesis logic separate from data loading. | `MeanReversionStrategy(z_score_threshold=2.0)`. | `src/athena/strategy/` |
| **Experiment** | A single execution of a Dataset + Feature Pipeline + Strategy + Simulation + Validation. | Atomic, reproducible unit of scientific falsification. | Experiment `EXP_20260901_001` with config YAML. | `src/athena/runner.py`, `src/athena/config/` |
| **Campaign** | Multi-experiment goal-driven investigation exploring a specific hypothesis space. | Prevents ad-hoc cherry-picking; accumulates Bayesian evidence. | Campaign `CMP_VOLATILITY_EXPANSION`. | `src/athena/campaign/` |
| **Trial** | A single parameter evaluation within an automated campaign or sweep. | Enables systematic exploration of parameter landscapes. | Trial `T004` (testing lookback=30). | `src/athena/orchestration/` |
| **Artifact** | Cryptographically hashed (SHA-256) outputs: reports, metrics, Parquet. | Guarantees auditability and tamper-evident provenance. | `artifacts/EXP_001/report.json`. | `src/athena/storage/` |
| **Report** | Visual and tabular synthesis of statistical tests and equity curves. | Enables the operator to evaluate risk, drawdown, and statistical edge. | `tearsheet.html` with equity curves & DSR metrics. | `src/athena/reporting/` |
| **Evidence** | Formal statistical proof bundles tied to immutable experiment IDs. | Grounds AI Scientist claims in reality; prevents hallucinations. | `EvidenceBundle(experiment_id="EXP_001", dsr=0.96)`. | `src/athena/scientist/evidence/` |
| **Scientist** | AI assistant that analyzes evidence, answers questions, and proposes trials. | Automates literature review and hypothesis synthesis from real runs. | `ResearchReasoningEngine` querying catalog. | `src/athena/scientist/` |
| **Director** | Top-level state machine managing research roadmaps, budgets, and gates. | Allocates compute resources and enforces human sign-offs. | `AutonomousResearchDirector` FSM. | `src/athena/director/` |

---

## 4. How ATHENA Works End-to-End

Every research investigation in ATHENA proceeds through seven deterministic stages:

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Hari Om
    participant Config as ExperimentConfig
    participant Data as DataCleaner & Loader
    participant Features as FeaturePipeline
    participant Strat as StrategySDK
    participant Sim as Simulator
    participant Val as StatisticalValidator
    participant Storage as StorageRepository

    Operator->>Config: Define experiment YAML (Dataset, Params, Models)
    Config->>Config: Validate schema with Pydantic
    Config->>Data: Load dataset by ID / Path
    Data->>Data: Verify SHA-256 & Clean OHLCV (Strict Monotonicity)
    Data->>Features: Pass PyArrow Table
    Features->>Features: Execute causal transformers (Audit Leakage)
    Features->>Strat: Pass FeatureMatrix
    Strat->>Strat: Generate discrete positions (-1, 0, 1)
    Strat->>Sim: Pass Signals & Cleaned Table
    Sim->>Sim: Apply Linear Slippage & Maker/Taker Fees
    Sim->>Val: Pass SimulationResult (Equity, Trades, Returns)
    Val->>Val: Calculate DSR, PSR, CPCV paths, or Walk-Forward splits
    Val->>Storage: Return ValidationResult & Metrics Dict
    Storage->>Storage: Write SHA-256 Checksum, Parquet, and Tearsheet
    Storage-->>Operator: Emit Complete Experiment Record
```

### Failure Paths & Fail-Closed Behavior
1. **Config Validation Failure**: If a parameter is negative or schema is invalid, execution halts at Stage 1 before reading disk.
2. **Data Leakage Detection**: `FeaturePipeline(audit_leakage=True)` checks for future indexing; if future data is referenced, it raises `FeatureCalculationError`.
3. **Execution Drag Failure**: If slippage or transaction fees exceed trade profitability, the simulation logs negative net equity; it does not hide fees.
4. **Validation Rejection**: If an experiment achieves a high nominal Sharpe (e.g., 2.5) across 500 trials, the Deflated Sharpe Ratio (DSR) drops below 0.95. The experiment status is marked **FAIL** to prevent false discovery.

---

## 5. Starting ATHENA

ATHENA runs natively on Windows 11 / Windows Server in the dedicated Python 3.12 virtual environment (`.venv312`).

### 1. Environment Verification
Open Windows PowerShell (Run as Administrator or standard terminal in `D:\Athena`):
```powershell
Set-Location -Path D:\Athena
.\.venv312\Scripts\python.exe --version
# Expected: Python 3.12.x
```

### 2. Development & Workspace Server Launch
To start the interactive research workspace:
```powershell
# Method A: Direct PowerShell Script (Recommended)
.\scripts\start_athena.ps1

# Method B: Direct Uvicorn Command
.\.venv312\Scripts\python.exe -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000

# Method C: CLI Workspace Command
.\.venv312\Scripts\python.exe -m athena.cli workspace --host 127.0.0.1 --port 8000
```
The server binds exclusively to the loopback interface (`http://127.0.0.1:8000`). Output is streamed to the console and logged to `D:\Athena\logs\athena_server.log`.

### 3. Health Check
Verify that the workspace is operational:
```powershell
curl http://127.0.0.1:8000/api/v1/dashboard/overview
```
Or open your browser to: `http://127.0.0.1:8000`

### 4. Stopping ATHENA
```powershell
.\scripts\stop_athena.ps1
```
This script finds the Uvicorn process listening on port 8000 and terminates it gracefully.

---

## 6. ATHENA UI Guide

The ATHENA UI is a zero-build, modular single-page application located in `src/athena/workspace/static/`.

### 1. Dashboard (`#/dashboard`)
- **Purpose**: High-level telemetry of the research laboratory.
- **Displays**: Total registered datasets (24/24), total executed experiments, active research campaigns, system CPU/RAM usage, and recent activity timeline.
- **Safe Actions**: Viewing statistics; clicking "Quick Actions" to start an experiment.

### 2. Datasets (`#/datasets`)
- **Purpose**: Institutional Corpus Browser and Metadata Viewer.
- **Displays**: All 24 canonical MT5 datasets across Forex and Metals. Shows candle count, date range, validation health score (e.g., 98.51 to 100.0), and research eligibility badges (`AVAILABLE / ELIGIBLE`).
- **Safe Actions**: Inspecting dataset metadata, downloading validation reports.

### 3. Research Workspace (`#/research`)
- **Purpose**: The primary interactive workbench for manual experiment configuration.
- **Displays**: Interactive form to choose Dataset ID, Feature Pipeline parameters, Strategy algorithm, Simulation parameters (initial capital, slippage, fee), and Validator type (Statistical, CPCV, Walk-Forward).
- **Controls**: "Run Experiment" button dispatches execution via `POST /api/v1/research/submit`.
- **Interpreting Results**: Real-time console logs stream the 7-stage execution.

### 4. Experiments Catalog (`#/experiments`)
- **Purpose**: Searchable, historical archive of all executed experiments.
- **Displays**: Experiment ID, Timestamp, Strategy, Symbol, Net PnL, Nominal Sharpe, Deflated Sharpe (DSR), Max Drawdown.
- **Safe Actions**: Clicking any row loads the detailed HTML tearsheet and artifact manifest.

### 5. Campaigns (`#/campaigns`)
- **Purpose**: Multi-trial hypothesis exploration manager.
- **Displays**: Active and completed research campaigns, Bayesian evidence accumulation curves, trial progress bars, and state machine badges (`PENDING`, `RUNNING`, `PAUSED`, `COMPLETED`).
- **Safe Actions**: Pausing or resuming campaigns via the Campaign Scheduler.

### 6. Knowledge Graph (`#/graph`)
- **Purpose**: Visual institutional memory of all empirical relationships.
- **Displays**: Interactive force-directed node graph:
  - Blue nodes = Datasets
  - Green nodes = Supported Hypotheses
  - Red nodes = Contradicted Hypotheses / Refuted Strategies
  - Gray nodes = Experiment Runs
- **Safe Actions**: Filtering by asset class or hypothesis; clicking nodes to view citations.

### 7. AI Scientist (`#/scientist`)
- **Purpose**: Zero-hallucination research assistant.
- **Displays**: Chat interface for hypothesis querying, proposal review, and citation audit.
- **Safe Actions**: Asking questions about completed research (e.g., "Why does EURUSD 1H momentum fail in Asian session?").

### 8. Research Director (`#/director`)
- **Purpose**: Strategic governance and compute allocation.
- **Displays**: Expected Value of Research (EVR) rankings, compute budget consumption, active roadmaps, and pending human approval tokens.
- **Controls**: "Approve Token" button allowing the operator to authorize high-compute campaigns.

### 9. Comparison (`#/comparison`)
- **Purpose**: Side-by-side comparative analysis of two or more experiments.
- **Displays**: Equity curve overlays, drawdown comparisons, and metric delta tables.

---

## 7. Dataset System

### The 24/24 Institutional Corpus
ATHENA contains a standardized 24-dataset research corpus exported from MetaTrader 5, encompassing Forex (`EURUSD`, `GBPUSD`, `USDJPY`, `AUDUSD`, `USDCAD`, `USDCHF`, `NZDUSD`, `EURGBP`, `EURJPY`, `GBPJPY`) and Metals (`XAUUSD`) across granularities (`1M`, `5M`, `15M`, `1H`, `4H`, `1D`).

### Tracked Metadata vs. Private Market Data
To maintain clean source control and satisfy compliance:
- **Tracked in Git**: `datasets/dataset_registry.yaml`, `datasets/registry/registry.json`, `datasets/metadata/DS_*.json`, and `datasets/validation/DS_*.json`.
- **Excluded from Git (`.gitignore`)**: `datasets/raw/` (raw CSV exports) and `datasets/parquet/` (converted binary columnar data).
- **Public CI Protection**: Public GitHub Actions runs test logic using mock/isolated data via pytest marker `-m "not corpus and not live_nvidia"`.

### Dataset Ingestion & Validation Pipeline
When raw MT5 CSV files are introduced:
1. `DataValidator` checks for strictly increasing UTC timestamps, non-negative volumes, and `High >= Low`, `High >= Open`, `High >= Close`.
2. `DatasetHealthCalculator` computes a score from 0 to 100 based on missing candle gap ratios.
3. `ParquetConverter` compresses raw data into snappy-compressed columnar Parquet.
4. `FingerprintEngine` computes the canonical SHA-256 checksum of both raw and processed representations.
5. If health score >= 90.0 and zero critical schema errors exist, `research_eligible` is set to `True`.

---

## 8. Dataset IDs and Registry

Every dataset is assigned an immutable, zero-padded identifier:
`DS_000001` through `DS_000024`.

### Assigning & Resolving IDs
- Registry file: `datasets/registry/registry.json`
- Counter file: `datasets/registry/counter.json`
- IDs are **strictly monotonic and non-reusable**. If a dataset is deprecated or purged, its ID is retired permanently.
- `DataManagementService.get_dataset("DS_000001")` resolves the physical Parquet path and verifies its SHA-256 before handing PyArrow tables to research pipelines.

---

## 9. Features

ATHENA enforces causal, leak-free feature engineering through `athena.features`.

### Implemented Feature Transformers
1. `ATRFeatureTransformer`: Average True Range with causal pre-sample warm-up.
2. `FractionalDiffTransformer`: Preserves memory while achieving stationarity via fractional differentiation.
3. `RollingVolatilityTransformer`: Realized volatility and standard deviation estimators.
4. `RollingZScoreTransformer`: Standardized rolling price deviation metrics.
5. `RSIFeatureTransformer`: Relative Strength Index momentum oscillator.

### Zero-Leakage Architecture
- All feature calculations compute exclusively on past rows `[0 : t]`.
- Feature transformers must inherit from `AbstractFeatureTransformer` and implement `.transform(table: pa.Table) -> FeatureMatrix`.
- If an algorithm references `iloc[t + 1]`, `FeaturePipeline` raises `FeatureCalculationError` and aborts the run.

---

## 10. Strategies

Strategies convert `FeatureMatrix` tables into discrete target positions:
- `+1`: Long exposure
- `0`: Flat / Neutral
- `-1`: Short exposure

### Implemented Baseline Strategies
1. `MeanReversionStrategy`: Identifies statistical price extremes via rolling z-scores and opens counter-trend positions expecting reversion to the mean.
2. `TrendFollowingStrategy`: Identifies directional momentum across multi-period breakouts and rides persistent price trends.

### Adding a Strategy
New strategies inherit from `athena.strategy.base.AbstractStrategy` and register with `@STRATEGY_REGISTRY.register("MyStrategyName")`. They must never perform data loading, portfolio sizing, or transaction fee deduction internally—the `Simulator` handles execution mechanics.

---

## 11. Experiments

An **Experiment** is the fundamental atomic record in ATHENA.
- **Creation**: Specified via an `ExperimentConfig` YAML file or via `POST /api/v1/research/submit`.
- **Lifecycle**: `SUBMITTED` → `VALIDATING_CONFIG` → `LOADING_DATA` → `CALCULATING_FEATURES` → `GENERATING_SIGNALS` → `SIMULATING` → `VALIDATING` → `PUBLISHED`.
- **Reproducibility**: Because random seeds, configuration parameters, and dataset SHA-256 checksums are recorded, any experiment can be reproduced bit-for-bit at any time.

---

## 12. Campaigns

A **Campaign** (`athena.campaign`) is a structured sequence of experiments aimed at answering a broader research question (e.g., "Does London Session range expansion persist across all major currencies?").

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Formulate Research Question & Hypotheses
    DRAFT --> INITIALIZED: Validate Config & Seed Ledger
    INITIALIZED --> RUNNING: Dispatch Trials via CampaignScheduler
    RUNNING --> PAUSED: Operator Pause or Budget Exceeded
    PAUSED --> RUNNING: Operator Resumes Execution
    RUNNING --> COMPLETED: All Hypotheses Evaluated & Evidenced
    RUNNING --> TERMINATED: Falsification Stop Rule or Error
    COMPLETED --> [*]
    TERMINATED --> [*]
```

### Difference Between Core Terms
- **Experiment**: Single evaluation of 1 dataset + 1 strategy + 1 set of parameters.
- **Trial**: An individual iteration within an automated parameter search.
- **Campaign**: A stateful container of multiple experiments governed by a research objective, Bayesian evidence accumulation, and an audit ledger.

---

## 13. Autonomous Research Loop

The Autonomous Loop enables the system to generate hypotheses, test them, record evidence, and formulate subsequent proposals without manual prompting.

```mermaid
flowchart TD
    Obj["1. Research Objective Established"] --> Dir["2. Research Director Evaluates EVR"]
    Dir --> Gate{{"3. Human Approval Gate"}}
    Gate -->|Approved| Camp["4. Campaign Dispatched"]
    Camp --> Pipe["5. PipelineRunner Executes Experiments"]
    Pipe --> Evid["6. Evidence Bundle Stored & Hashed"]
    Evid --> Sci["7. AI Scientist Evaluates Outcomes"]
    Sci --> KG["8. Knowledge Graph Updated"]
    Sci -->|New Hypotheses| Dir
    Gate -->|Rejected| Term["Campaign Terminated / Logged"]
```

### Invariants of the Autonomous Loop
- **Autonomous Execution**: Data loading, feature calculation, simulation, and reporting occur autonomously.
- **Approval Required**: No campaign exceeding compute budget limits or proposing structural changes can execute without human sign-off.
- **Live Trading Exclusion**: The autonomous loop has no connection to live order execution.

---

## 14. AI Scientist

The AI Research Scientist (`athena.scientist`) acts as a quantitative research assistant.
- **Zero Hallucination Rule**: The Scientist is strictly forbidden from asserting empirical facts without citing a registered `experiment_id` and verified metric.
- **Citation Validator**: Every claim generated by the LLM is intercepted by `CitationValidator`. If a claim references an invalid experiment ID or fabricates a Sharpe ratio, `UncitedEvidenceError` is raised and the response is rejected.
- **Deterministic Fallback**: When external LLM APIs (NVIDIA AI Foundation) are unavailable or offline, `DeterministicScientist` provides template-driven, statistically rigorous answers based directly on database query results.

---

## 15. Research Director

The Autonomous Research Director (`athena.director`) manages the laboratory's agenda:
- **Expected Value of Research (EVR)**: Prioritizes research questions that offer maximum information gain with minimal compute cost.
- **Compute Budgeter**: Enforces CPU and time budgets per campaign to prevent runaway sweeps.
- **Finite State Machine**: Moves strictly between states (`IDLE`, `PLANNING`, `AWAITING_APPROVAL`, `EXECUTING`, `EVALUATING`, `PAUSED`).

---

## 16. Human Approval

ATHENA enforces a strict **Human Approval Gate** (`HumanApprovalGate`):
- When a campaign requires authorization, the Director generates a cryptographically random approval token (e.g., `appr_9a8f7c...`).
- The system enters state `AWAITING_APPROVAL` and pauses.
- The operator can inspect the proposed research in the UI or CLI (`athena director approve --token <token>`).
- If approved, execution resumes. If rejected, the campaign is logged as `REJECTED` in the ledger, preventing accidental re-execution.

---

## 17. Knowledge Graph

The Research Knowledge Graph (`athena.knowledge`) stores long-term memory:
- **Nodes**: Represent `Dataset`, `Experiment`, `Finding`, `Hypothesis`, and `Strategy`.
- **Edges**: Represent relationships such as `SUPPORTS`, `CONTRADICTS`, `TESTED_ON`, and `DERIVED_FROM`.
- **Contradiction Detector**: Flags when Experiment A shows profitability on EURUSD while Experiment B demonstrates catastrophic loss on GBPUSD under the same regime, prompting the Scientist to investigate regime sensitivity.

---

## 18. Reporting

ATHENA produces three standardized reports for every experiment:
1. `report.md`: Lightweight Markdown summary designed for version-controlled documentation.
2. `report.json`: Full machine-readable dump containing equity series, trade lists, and statistical moments.
3. `tearsheet.html`: Standalone, interactive HTML report with embedded SVG performance charts, drawdowns, and monthly return heatmaps.

### Key Metrics Defined
- **Nominal Sharpe Ratio**: Ratio of excess return to standard deviation of returns. *Vulnerable to selection bias and sample length.*
- **Probabilistic Sharpe Ratio (PSR)**: Probability that the estimated Sharpe ratio exceeds a benchmark, adjusted for skewness and kurtosis.
- **Deflated Sharpe Ratio (DSR)**: Probability that the Sharpe ratio is non-zero after rigorously correcting for **data snooping, sample length, and the total number of historical trials tested**. *ATHENA requires DSR >= 0.95 for statistical significance.*
- **Maximum Drawdown (MDD)**: Peak-to-trough decline in portfolio equity.

---

## 19. Statistical Research Concepts Used by ATHENA

### 1. Deflated Sharpe Ratio (DSR)
- **What It Means**: Adjusts the Sharpe ratio downwards based on how many strategy variations you tested to find it.
- **Why ATHENA Uses It**: If you test 1,000 random strategies, several will appear profitable purely by luck. DSR filters out this noise.
- **Common Mistake**: Confusing nominal Sharpe (e.g., 2.1) with statistical edge. If you ran 500 trials, a 2.1 Sharpe might have a DSR of 0.30 (statistically meaningless).

### 2. Combinatorial Purged Cross-Validation (CPCV)
- **What It Means**: Splits historical data into $N$ groups and generates all combinations of $k$ test splits while purging observations adjacent to train/test boundaries.
- **Why ATHENA Uses It**: Eliminates lookahead leakage and auto-correlation overlap common in standard k-fold CV.

### 3. Stationary Block Bootstrap
- **What It Means**: Resamples blocks of historical price returns with random block lengths to generate synthetic yet distributionally authentic return paths.
- **Why ATHENA Uses It**: Evaluates strategy robustness without destroying volatility clustering and autocorrelation.

---

## 20. R001 — Market Session Structure Research Program

**Classification:** FROZEN RESEARCH (Historical Empirical Benchmark)
- **Research Question**: Do Asian, London, and New York market sessions display statistically distinct volatility expansion and directional transition characteristics across major Forex pairs?
- **Key Methodologies**: UTC Session Window Partitioning, Trading-Day Block Resampling, Directional Contingency Tables, Friedman Tests, Wilcoxon Signed-Rank Tests, Holm-Bonferroni Family A & B adjustments.
- **Outcome**: Confirmed that London session exhibits the highest Path-Based Expansion Ratio (PBER), while Asian session exhibits strong mean-reverting boundary containment.
- **Status**: Code and results frozen in `src/athena/research/r001/`. Immutable historical baseline.

---

## 21. R002 — Intraday Session Volatility Hierarchy Program

**Classification:** FROZEN RESEARCH (Historical Empirical Benchmark)
- **Research Question**: Does an invariant volatility hierarchy ($London > New York > Asian$) hold across Forex instruments, timeframes, and market regimes?
- **Key Methodologies**: Normalized Session Range (NSR), Stationary Block Bootstrap, Four Robustness Gates (Symbol Generalization, Timeframe Stability, Temporal Split, Regime Invariance).
- **Outcome**: Validated the volatility hierarchy on major currencies; established the **multi-resolution pseudo-replication qualification** (proving that 5m, 15m, 1h, and 4h data derived from the same price stream cannot be treated as independent confirmatory samples).
- **Status**: Code and results frozen in `src/athena/research/r002/`. Immutable historical baseline.

---

## 22. Research Integrity & Scientific Protections

ATHENA enforces twelve architectural firewalls:
1. **No Synthetic Production Data**: All strategy evaluations use real, validated MT5 data.
2. **No Live Trading**: Zero broker connectivity.
3. **Fail-Closed Validation**: If a dataset has corrupted rows or missing timestamps, the run aborts immediately.
4. **Leakage Prevention**: All rolling windows use strictly past-closed data.
5. **Cryptographic Provenance**: Every artifact is stamped with the Git commit hash and SHA-256 input checksums.
6. **Immutable Historical Research**: R001, R002, and `v1.0.0` cannot be rewritten.
7. **No Metric Fabrication**: All returns, drawdowns, and Sharpe ratios are calculated by verified math routines.
8. **Multiple Testing Control**: Deflated Sharpe calculations track trial count history.
9. **Zero Silent Error Swallowing**: Exceptions are logged with full stack traces and halt pipelines.
10. **Human-in-the-Loop Sign-off**: High-impact campaigns require operator approval tokens.
11. **Strict Type Safety**: Full codebase enforced via `mypy --strict` across all 236 source files.
12. **Private Data Separation**: Proprietary tick/OHLCV data is quarantined outside of source control.

---

## 23. How to Research a New Strategy

Follow this scientific protocol:
1. **Formulate a Falsifiable Hypothesis**: State the economic or behavioral reason for the edge (e.g., "Post-London open momentum continues if ATR expands > 1.5x Asian average").
2. **Select Canonical Datasets**: Choose representative pairs (e.g., `DS_000004` EURUSD 15M and `DS_000006` GBPUSD 15M).
3. **Construct Features**: Define required metrics using causal transformers.
4. **Implement Strategy Logic**: Code the rule in a new `AbstractStrategy` subclass.
5. **Execute Single Baseline Run**: Verify that signals generate expected trade entries/exits without errors.
6. **Apply Realistic Friction**: Set conservative slippage (e.g., 0.5 pip) and maker/taker commissions.
7. **Subject to Statistical Validation**: Run CPCV (10 splits) and Monte Carlo Block Bootstrap.
8. **Inspect Deflated Sharpe Ratio**: If DSR < 0.95, reject the hypothesis. Do not curve-fit parameters to make it pass.
9. **Document in Knowledge Graph**: Record the finding, whether positive or negative.

---

## 24. How to Add a New Strategy

1. Create a new file in `src/athena/strategy/my_strategy.py`:
```python
from athena.features.base import FeatureMatrix
from athena.strategy.base import AbstractStrategy, SignalDataFrame
from athena.strategy.signals import STRATEGY_REGISTRY
import pyarrow.compute as pc

@STRATEGY_REGISTRY.register("VolatilityBreakoutStrategy")
class VolatilityBreakoutStrategy(AbstractStrategy):
    def __init__(self, threshold_multiplier: float = 1.5) -> None:
        super().__init__(name="VolatilityBreakoutStrategy")
        self.threshold_multiplier = threshold_multiplier

    def generate_signals(self, features: FeatureMatrix) -> SignalDataFrame:
        # Implement deterministic causal signal generation logic
        ...
```
2. Export the strategy in `src/athena/strategy/__init__.py`.
3. Add a dedicated unit test in `tests/unit/test_my_strategy.py`.
4. Run validation: `pytest tests/unit/test_my_strategy.py`.

---

## 25. How to Add a New Feature

1. Create a new transformer in `src/athena/features/transformers.py`:
```python
from athena.features.base import AbstractFeatureTransformer
from athena.features.transformers import FEATURE_TRANSFORMER_REGISTRY
import pyarrow as pa

@FEATURE_TRANSFORMER_REGISTRY.register("BollingerBandsTransformer")
class BollingerBandsTransformer(AbstractFeatureTransformer):
    def __init__(self, period: int = 20, num_std: float = 2.0) -> None:
        super().__init__(name="BollingerBandsTransformer")
        self.period = period
        self.num_std = num_std

    def transform(self, table: pa.Table) -> pa.Table:
        # Compute strictly causal rolling bands
        ...
```
2. Write unit tests verifying that output rows match input rows and past data is not modified.

---

## 26. How to Add a New Dataset

1. Place your raw MT5 export CSV in a local staging directory.
2. Run the CLI import command:
```powershell
.\.venv312\Scripts\python.exe -m athena.cli dataset import `
  --path "D:\Staging\GBPUSD_M15.csv" `
  --symbol "GBPUSD" `
  --timeframe "15m" `
  --asset "forex" `
  --source "mt5"
```
3. The system will:
   - Validate schema and timestamp monotonicity.
   - Calculate health score.
   - Convert to Parquet.
   - Assign the next sequential ID (e.g., `DS_000025`).
   - Register the metadata in `datasets/registry/registry.json`.

---

## 27. How to Read an Experiment Result

When opening `tearsheet.html` or `report.md`:
1. **Check DSR (Deflated Sharpe Ratio)**: If DSR < 0.95, STOP. The result is consistent with luck.
2. **Check Trade Count**: If total trades < 100 over a multi-year period, the sample size is too small for statistical power.
3. **Check Max Drawdown Duration**: A strategy with a 2-year drawdown is emotionally and operationally unviable regardless of final return.
4. **Check Monthly Returns Heatmap**: Look for outlier months. If 80% of total profit came from a single market shock (e.g., March 2020), the strategy lacks continuous edge.
5. **Check Win Rate vs. Risk-Reward**: Ensure the edge does not rely on unbounded risk with tiny profits (martingale/grid characteristics).

---

## 28. Troubleshooting Guide

| Symptom | Likely Cause | Diagnosis | Safe Fix | What NOT to Do |
|---|---|---|---|---|
| **Server won't start on 8000** | Port 8000 already occupied by zombie process. | Run `Get-NetTCPConnection -LocalPort 8000`. | Run `.\scripts\stop_athena.ps1`. | Do NOT bind to 0.0.0.0. |
| **Dataset shows UNAVAILABLE** | Physical Parquet file missing from local NVMe. | Check `datasets/registry/registry.json` path. | Restore Parquet from primary backup. | Do NOT delete registry entries. |
| **DSR calculation is None** | Benchmark Sharpe not set or variance is zero. | Inspect `exp_config.validation` in YAML. | Ensure returns series has non-zero variance. | Do NOT fabricate arbitrary numbers. |
| **FeatureCalculationError** | Timestamp ordering inverted or future lookup. | Check input table monotonicity. | Run `DataCleaner().clean_ohlcv(table)`. | Do NOT disable leakage auditing. |
| **Approval token invalid** | Token expired or Director state mutated. | Run `athena director status`. | Regenerate proposal or check pending tokens. | Do NOT bypass HumanApprovalGate. |
| **NVIDIA Scientist error** | `NVIDIA_API_KEY` missing or expired. | Check `.env` file for key. | Key automatically falls back to Deterministic Scientist. | Do NOT hardcode secrets in code. |

---

## 29. Backup and Disaster Recovery

ATHENA implements a decoupled two-tier backup architecture (`docs/BACKUP_RECOVERY.md`):

### Primary Local Backup (Tier 1)
- **Target**: `D:\Athena_Backups\`
- **Command**:
  ```powershell
  .\scripts\backup_athena.ps1
  ```
- Backs up all dataset metadata, Parquet registries, experiment catalogs, knowledge graphs, and configuration files into SHA-256 verified ZIP archives.
- Excludes `.git`, `.venv312`, caches, and secrets.

### Secondary Offsite Replication (Tier 2)
- **Target**: Physical USB 3.2 NVMe or separate drive (e.g., `E:\Athena_Backups`).
- **Command**:
  ```powershell
  .\scripts\backup_athena.ps1 -EnableSecondaryReplication -SecondaryBackupPath "E:\Athena_Backups"
  ```
- Atomic staging: Writes to `.staging/<id>`, verifies SHA-256 directly from media, and only promotes to `snapshots/` upon 100% verification.

### Restoration Procedure
```powershell
.\scripts\restore_athena.ps1 -BackupArchive "D:\Athena_Backups\athena_backup_YYYYMMDD_HHMMSS"
```

---

## 30. Security & Access Control

1. **Localhost Binding**: Uvicorn binds strictly to `127.0.0.1`. It never listens on external network interfaces (`0.0.0.0`).
2. **Dual-Zone Zero Trust Ingress (ENG-32)**:
   - Zone A (`LOCAL_HOST`): Direct loopback access for local research.
   - Zone B (`REMOTE_TUNNEL`): Authenticated via Cloudflare Tunnel + Cloudflare Access SSO (`Cf-Access-Authenticated-User-Email`). Timing-safe secret verification via `hmac.compare_digest`.
3. **Token Bucket Rate Limiting**: In-memory limiter with bounded keys (2,000 max), TTL eviction, and endpoint tiering (Tier 0 to Tier 5).
4. **Secret Quarantining**: API keys reside exclusively in environment variables or `.env`. Never committed to Git.

---

## 31. Deployment Architecture

ATHENA is architected as a private, single-tenant research workstation:
- **Host**: Windows 11 Pro / Windows Server on bare-metal NVMe.
- **Service Manager**: Windows Task Scheduler (`scripts/register_athena_task.ps1`) for auto-restart on logon.
- **Remote Ingress (Optional)**: Cloudflare Tunnel daemon (`cloudflared`) pointing to `127.0.0.1:8000`.
- **Unsupported Deployments**: Multi-tenant SaaS, public web hosting, and Cloudflare Worker edge execution are intentionally unsupported due to heavy native NumPy/PyArrow requirements and private data isolation.

---

## 32. Development & Engineering Workflow

To maintain the rock-solid stability of ATHENA, every code change must follow this lifecycle:
1. **Pre-Flight Analysis**: Inspect repository and verify invariants before touching code.
2. **Implementation Plan**: Formulate an atomic checklist.
3. **Implementation**: Modify code cleanly without incidental file churn.
4. **Local Verification**:
   ```powershell
   .\.venv312\Scripts\python.exe -m pytest -m "not corpus and not live_nvidia" -q
   .\.venv312\Scripts\python.exe -m mypy --strict src/
   .\.venv312\Scripts\python.exe -m ruff check .
   .\.venv312\Scripts\python.exe -m pip_audit --local --skip-editable
   ```
5. **Git Hygiene**: Clean working tree, descriptive conventional commit, and immediate hard stop.

---

## 33. Testing & Verification Architecture

ATHENA enforces a multi-tier test suite (`832 passed` tests locally):
- `tests/unit/`: Component isolation tests (models, cleaners, algorithms).
- `tests/property/`: Hypothesis-based property tests checking mathematical invariants.
- `tests/integration/`: Multi-stage pipeline and autonomous loop tests.
- `tests/statistical/`: Zero-leakage verification and moment calculation tests.
- `tests/research/`: Regression benchmarks for frozen programs R001 and R002.

### Pytest Markers
- `not corpus`: Excludes tests that require the physical presence of multi-gigabyte MT5 files (enabling fast, hermetic CI).
- `not live_nvidia`: Excludes tests requiring live external LLM API keys.

---

## 34. Important Files and Directories

```text
D:\Athena\
├── .github/              # GitHub Actions workflows (CI, CodeQL, Nightly, Weekly)
├── artifacts/            # Local experiment outputs, reports, and knowledge graphs
├── benchmarks/           # Performance baselines and regression tracking JSONs
├── datasets/             # Canonical 24/24 MT5 dataset registries and metadata
│   ├── metadata/         # Tracked dataset JSON definitions (DS_000001 to DS_000024)
│   ├── registry/         # Registry index and ID counter
│   ├── raw/              # Untracked private raw MT5 CSV files
│   └── parquet/          # Untracked private converted Parquet files
├── docs/                 # Authoritative architecture guides and user manuals
├── logs/                 # Operational server logs (athena_server.log)
├── scripts/              # PowerShell operational engines (start, stop, backup, restore)
├── src/athena/           # Core production source code
│   ├── campaign/         # Level 8 Research Campaign Framework
│   ├── catalog/          # Experiment indexing and catalog search
│   ├── config/           # Pydantic schemas for experiments and sweeps
│   ├── core/             # EventBus, base exceptions, structured logging
│   ├── data/             # Level 2 market data ingestion, cleaners, PyArrow schemas
│   ├── datasets/         # Level 3 dataset management service and fingerprinting
│   ├── director/         # Level 10 Autonomous Research Director & Approval Gate
│   ├── features/         # Level 4 Causal Feature Engineering Pipeline
│   ├── knowledge/        # Level 8.5 Institutional Research Knowledge Graph
│   ├── orchestration/    # ENG-11 Multi-experiment sweep engine
│   ├── reporting/        # Level 7 Markdown, JSON, and HTML tearsheet engine
│   ├── research/         # Frozen empirical research programs (R001, R002)
│   ├── scientist/        # Level 9 AI Research Scientist & Citation Engine
│   ├── simulation/       # Level 5 Execution Simulator & Fee/Slippage Models
│   ├── storage/          # Level 7 Artifact Repository & SHA-256 verification
│   ├── strategy/         # Level 4 Strategy SDK and Signal Registry
│   ├── validation/       # Level 6 Statistical Falsification Suite (DSR, CPCV, WF)
│   └── workspace/        # Level 9 FastAPI server, static SPA UI, security middleware
└── tests/                # Full test suite (Unit, Property, Statistical, Integration)
```

---

## 35. Configuration Reference

### Key Environment Variables (`.env`)
| Variable | Description | Default | Security Notice |
|---|---|---|---|
| `ATHENA_HOST` | Host IP address for workspace server. | `127.0.0.1` | Must remain loopback. |
| `ATHENA_PORT` | Port number for workspace server. | `8000` | Standard internal port. |
| `NVIDIA_API_KEY` | API key for NVIDIA AI Foundation endpoints. | *Empty* | Never log or commit. |
| `ATHENA_TUNNEL_SECRET` | Shared secret for Cloudflare Tunnel ingress. | *Empty* | Verified with constant-time HMAC. |
| `ATHENA_RATE_LIMIT_ENABLED` | Enables Token Bucket rate limiter. | `true` | Prevents denial of service. |

---

## 36. Glossary

- **BCa Bootstrap**: Bias-Corrected and Accelerated bootstrap; a non-parametric method for generating accurate confidence intervals.
- **Causal Feature**: A feature computed using only data available at or before observation time $t$.
- **CPCV**: Combinatorial Purged Cross-Validation; prevents train-test leakage across overlapping financial time series.
- **DSR**: Deflated Sharpe Ratio; statistical probability that an observed Sharpe ratio is false discovery given $N$ trials.
- **EVR**: Expected Value of Research; a metric used by the Director to prioritize high-value research objectives.
- **PBER**: Path-Based Expansion Ratio; measures directional expansion efficiency within a market session window.
- **PSR**: Probabilistic Sharpe Ratio; measures the likelihood that a Sharpe ratio exceeds a benchmark given non-normal returns.
- **Zero Hallucination**: Architecture guaranteeing that an AI model can only cite verified empirical experiment records.

---

## 37. "I Just Opened ATHENA — What Do I Do?"

### Day 1 Quick Start
1. **Start the Laboratory**:
   ```powershell
   .\scripts\start_athena.ps1
   ```
2. **Open the Workspace**: Open your browser to `http://127.0.0.1:8000`.
3. **Inspect the Corpus**: Click **Datasets** in the navigation bar. Confirm that all 24 datasets show green `AVAILABLE` badges.
4. **Review an Existing Result**: Click **Experiments** and open the tearsheet for a historical run to familiarize yourself with the charts.
5. **Ask the Scientist**: Click **Scientist** and enter:
   `"What session displays the highest directional persistence in EURUSD?"`
   Inspect the answer and its citations.
6. **Shut Down**: When finished, run `.\scripts\stop_athena.ps1`.

---

## 38. "I Want to Research a Strategy — What Do I Do?"

1. [ ] Define your hypothesis in plain English: *Why should this trade work?*
2. [ ] Identify market pair and timeframe (e.g., `DS_000002` XAUUSD 5M).
3. [ ] Check existing knowledge graph nodes to see if this has already been refuted.
4. [ ] Build or reuse feature transformers in `src/athena/features/`.
5. [ ] Code strategy logic in `src/athena/strategy/`.
6. [ ] Configure an experiment YAML specifying slippage (0.5 pip) and maker/taker fees.
7. [ ] Run the experiment:
   ```powershell
   .\.venv312\Scripts\python.exe -m athena.cli run --config my_experiment.yaml
   ```
8. [ ] Open generated `tearsheet.html`.
9. [ ] Check Deflated Sharpe Ratio (DSR). Is it $\ge 0.95$?
10. [ ] If yes, run CPCV cross-validation across multiple folds.

---

## 39. "I Want to Modify ATHENA — What Do I Do?"

1. [ ] Check `git status --short`. Ensure working tree is clean.
2. [ ] Review [Section 40 (NEVER DO THIS)](#40-never-do-this-cardinal-invariants).
3. [ ] Make changes only to targeted files in `src/athena/`.
4. [ ] Run full test suite:
   ```powershell
   .\.venv312\Scripts\python.exe -m pytest -m "not corpus and not live_nvidia" -q
   ```
5. [ ] Run static type analysis:
   ```powershell
   .\.venv312\Scripts\python.exe -m mypy --strict src/
   ```
6. [ ] Run linter:
   ```powershell
   .\.venv312\Scripts\python.exe -m ruff check .
   ```
7. [ ] Run security scan:
   ```powershell
   .\.venv312\Scripts\python.exe -m pip_audit --local --skip-editable
   ```
8. [ ] Commit with clean conventional commit message.

---

## 40. "NEVER DO THIS" (Cardinal Invariants)

> [!CAUTION]
> Violating any of these rules invalidates the scientific integrity of ATHENA and compromises research validity.

1. **NEVER inject synthetic data into production research**: All empirical conclusions must rest on verified, authentic market data.
2. **NEVER bypass dataset validation**: If a dataset fails schema or monotonicity checks, fix the source data; never force an override.
3. **NEVER disable feature leakage protection**: Lookahead bias produces phantom profits that vanish in live trading.
4. **NEVER rewrite or mutate frozen research**: R001, R002, and release tag `v1.0.0` are historical scientific records and must remain immutable.
5. **NEVER treat a backtest Sharpe ratio as proof of an edge**: Always require Deflated Sharpe Ratio (DSR $\ge 0.95$) and CPCV cross-validation.
6. **NEVER silently swallow research errors**: Use explicit try/except blocks that log full traces and fail closed.
7. **NEVER commit private MT5 data or credentials**: Parquet files, raw CSVs, `.env`, and API keys must remain strictly out of Git.
8. **NEVER connect live broker execution**: ATHENA is a research laboratory, not an execution engine.
9. **NEVER weaken test assertions to make CI green**: If a test fails, find the root cause; never remove test cases or weaken tolerances.
10. **NEVER create dummy files to satisfy external third-party tools**: Do not create fake Wrangler/Cloudflare files on a pure Python quantitative framework.
