# ATHENA Operator Manual
**The Definitive Practical Guide to Quantitative Research Operations**

* **Document Version:** 2.0.0
* **Target Audience:** Primary Operator & Quantitative Researcher (Hari Om)
* **Repository Path:** `D:\Athena`
* **Classification:** Institutional Operations Manual
* **Status:** Authoritative Single Source of Truth for Platform Operation

---

## Table of Contents

1. [What ATHENA Is](#1-what-athena-is)
2. [The ATHENA Mental Model](#2-the-athena-mental-model)
3. [Local Startup](#3-local-startup)
4. [First 5 Minutes Checklist](#4-first-5-minutes-checklist)
5. [Dashboard Home](#5-dashboard-home)
6. [Top Bar](#6-top-bar)
7. [Sidebar Navigation](#7-sidebar-navigation)
8. [Dataset Management](#8-dataset-management)
9. [Understanding Timeframes](#9-understanding-timeframes)
10. [Research Workspace](#10-research-workspace)
11. [Strategies](#11-strategies)
12. [Features](#12-features)
13. [Experiments](#13-experiments)
14. [Running Research](#14-running-research)
15. [Human Approval](#15-human-approval)
16. [Campaign Manager](#16-campaign-manager)
17. [Experiment Timeline](#17-experiment-timeline)
18. [Results](#18-results)
19. [Core Metrics](#19-core-metrics)
20. [Statistical Validation](#20-statistical-validation)
21. [Multiple Testing](#21-multiple-testing)
22. [Out-of-Sample Research](#22-out-of-sample-research)
23. [CPCV (Combinatorial Purged Cross-Validation)](#23-cpcv-combinatorial-purged-cross-validation)
24. [Walk-Forward](#24-walk-forward)
25. [Reports](#25-reports)
26. [Evidence Browser](#26-evidence-browser)
27. [Knowledge Graph](#27-knowledge-graph)
28. [Contradiction Explorer](#28-contradiction-explorer)
29. [Scientist Chat](#29-scientist-chat)
30. [Director](#30-director)
31. [Artifacts](#31-artifacts)
32. [Live Monitoring](#32-live-monitoring)
33. [Research Safety](#33-research-safety)
34. [A Complete Example Workflow](#34-a-complete-example-workflow)
35. [First Real Strategy — S001](#35-first-real-strategy--s001)
36. [How to Read a Bad Result](#36-how-to-read-a-bad-result)
37. [How to Decide What to Do Next](#37-how-to-decide-what-to-do-next)
38. [Troubleshooting](#38-troubleshooting)
39. [Operator Checklist](#39-operator-checklist)
40. [Command Reference](#40-command-reference)
41. [Architecture at a Glance](#41-architecture-at-a-glance)
42. [Glossary](#42-glossary)
43. [If You Only Remember 10 Things](#43-if-you-only-remember-10-things)

---

## 1. What ATHENA Is

ATHENA is an institutional-grade, research-first quantitative experimentation laboratory. Its sole purpose is to test hypotheses on historical financial market data with mathematical rigor, zero look-ahead bias, and verifiable reproducibility.

### What ATHENA Does:
* Ingests, sanitizes, and indexes historical market time-series in high-performance Apache Parquet format.
* Calculates mathematical and statistical market features without looking into the future.
* Simulates quantitative strategies against historical price bars with realistic friction (spread, commission, slippage).
* Performs rigorous statistical hypothesis testing (Deflated Sharpe Ratio, Probabilistic Sharpe Ratio, Combinatorial Purged Cross-Validation, Walk-Forward Analysis, and Monte Carlo resampling).
* Preserves an immutable, SHA256-fingerprinted audit trail of all research code, configurations, data inputs, and reports.
* Maintains a Bayesian Knowledge Graph of empirical findings, edge relationships, and contradictions.

### What ATHENA Does NOT Do:
> [!IMPORTANT]
> **CRITICAL OPERATIONAL BOUNDARY:**
> * ATHENA is **NOT** a live trading system.
> * ATHENA does **NOT** connect to live broker execution APIs.
> * ATHENA does **NOT** place market, limit, or stop orders.
> * ATHENA does **NOT** automatically manage live funds, prop-firm accounts, or brokerage accounts.
> * ATHENA does **NOT** run as an automated "trading bot" or MetaTrader Expert Advisor (EA).

ATHENA is where you discover whether an edge actually exists before you ever risk real capital. It is designed to save you from curve-fitting, p-hacking, and financial self-deception.

---

## 2. The ATHENA Mental Model

Every piece of work in ATHENA follows a strict, one-way scientific pipeline:

```text
YOU (Operator)
  ↓
Research Question
  ↓
Dataset
  ↓
Features
  ↓
Strategy
  ↓
Experiment
  ↓
Simulation
  ↓
Validation
  ↓
Evidence
  ↓
Report
  ↓
Research Decision
```

### Stage Breakdown

| Stage | What is it? | Why does it exist? | What goes in? | What comes out? |
| :--- | :--- | :--- | :--- | :--- |
| **YOU** | The human researcher and operator (Hari Om). | To provide human judgment, formulate hypotheses, and enforce governance. | Curiosities, observations, ideas. | Formal research questions. |
| **Research Question** | A clear, testable, falsifiable statement. | Prevents random data-mining; establishes what null hypothesis we are testing. | Plain English hypothesis. | Hypothesis specification ($H_0$ and $H_1$). |
| **Dataset** | Clean, immutable historical market bars (Parquet). | Provides ground truth time-series with zero missing or distorted values. | MT5 raw CSV / Parquet catalog. | Validated price table (OHLCV). |
| **Features** | Derived mathematical indicators (e.g. Volatility, Z-Scores). | Transforms raw price into stationary or descriptive signals with zero look-ahead. | Price table. | FeatureMatrix (aligned columns). |
| **Strategy** | Mathematical decision rules for entry, exit, and sizing. | Converts features into discrete portfolio target weights `[-1.0, 1.0]`. | FeatureMatrix + Parameters. | Position weight time-series. |
| **Experiment** | An immutable execution package binding data, strategy, and config. | Guarantees complete reproducibility and auditability of the run. | Strategy + Dataset + Parameters. | Experiment ID + Config record. |
| **Simulation** | The historical backtest engine with transaction friction. | Calculates what would have happened historically under realistic costs. | Experiment package + Price bars. | Equity curve, Trade log, Position log. |
| **Validation** | Statistical hypothesis tests (DSR, PSR, CPCV, Walk-Forward). | Determines if the simulation result is genuine alpha or lucky noise. | Equity curve & returns + Trial count. | Significance decision ($p$-value, DSR). |
| **Evidence** | Cryptographically signed, immutable record of results. | Prevents rewriting history; ensures negative results are remembered. | Validation output + Logs + Hashes. | Knowledge Node & Evidence Bundle. |
| **Report** | Human-readable tearsheet with diagnostic vector charts. | Translates complex statistical data into actionable visual insights. | Evidence + Metrics + Equity curve. | Standalone HTML / SVG Tearsheet. |
| **Research Decision** | The human decision: promote, reject, or refine. | Closes the loop; determines whether the hypothesis survived scrutiny. | Completed Report + Knowledge Graph. | Next research action or milestone. |

---

## 3. Local Startup

ATHENA is designed to run entirely on your local machine (`127.0.0.1`). No external servers, cloud subscriptions, or Cloudflare tunnels are required for local research.

### Verified Startup Procedure

1. **Open PowerShell** on your Windows workstation.
2. **Navigate to the ATHENA repository directory:**
   ```powershell
   cd D:\Athena
   ```
3. **Activate the verified Python virtual environment:**
   ```powershell
   .\.venv312\Scripts\Activate.ps1
   ```
4. **Launch the FastAPI Workspace Server:**
   ```powershell
   python -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
   ```
5. **Open your browser** and visit:
   ```text
   http://127.0.0.1:8000
   ```

### What Successful Startup Looks Like in the Terminal
```text
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

### Essential Rules:
* **Leave the Terminal Open:** The PowerShell window running Uvicorn must remain open. If you close that terminal, ATHENA shuts down immediately.
* **How to Stop ATHENA:** In the PowerShell window running Uvicorn, press `Ctrl + C`. Wait a few seconds for the process to terminate cleanly.
* **Localhost Loopback:** ATHENA is strictly bound to `127.0.0.1`. It does not expose your data or research to your local network or the public internet.

---

## 4. First 5 Minutes Checklist

When you launch ATHENA, follow this checklist before doing any research:

- [ ] **1. Start Server:** Launch Uvicorn in PowerShell and confirm `Application startup complete`.
- [ ] **2. Open Dashboard:** Navigate to `http://127.0.0.1:8000` in your web browser.
- [ ] **3. Check WebSocket Status:** Look at the top-right bar. Confirm it displays `WS [●] CONNECTED`.
- [ ] **4. Check Director State:** Confirm the top bar displays `DIRECTOR IDLE`.
- [ ] **5. Open Dataset Management:** Click `05 Dataset Management` in the left sidebar (or press `g a`).
- [ ] **6. Verify Target Corpus:** Confirm the catalog shows `24` registered datasets and `[ Target Corpus Matrix (24/24) ]`.
- [ ] **7. Inspect a Dataset:** Click `Inspect` on `DS_000001 (XAUUSD 1m)` and verify preview rows render properly.
- [ ] **8. Open Research Workspace:** Click `02 Research Workspace` in the sidebar (or press `g r`).
- [ ] **9. Check Available Strategies:** Confirm `MeanReversionStrategy` and `TrendFollowingStrategy` are present in the dropdown.
- [ ] **10. Stand Down:** Do **NOT** execute an experiment run until you have formulated a hypothesis and reviewed your parameter grid.

---

## 5. Dashboard Home

The **Dashboard Home** (`#/` or `#/dashboard`) is your mission control center. It gives you an immediate summary of system health, active compute, catalog size, and recent research findings.

```text
+---------------------------------------------------------------------------------------------------+
| [//] Research OS Home Dashboard                                [ IMPORT ] [ + NEW ] [ RUN ] [ REP]|
+---------------------------------------------------------------------------------------------------+
| WS: CONNECTED  |  Director: IDLE  |  Running: 0  |  CPU: 12%  |  RAM: 34%  |  Queue: 0 Jobs       |
+---------------------------------------------------------------------------------------------------+
| DATASETS: 24   | EXPERIMENTS: 3   | FINDINGS: 0  | JOBS: 0    | AVG DSR: 0 | AVG SHARPE: 0        |
+---------------------------------------------------------------------------------------------------+
| [ SUCCESS RATE ]      | [ RESEARCH PROGRESS ]    | [ VALIDATION PASS ]    | [ DATASET GROWTH ]    |
| ~~~~~~~~~~~~          | /                        | ~~\__                  | /                     |
+---------------------------------------------------------------------------------------------------+
| [EXP] Recent Experiments                     | [KNG] Latest Knowledge Discoveries                 |
| - EXP_INTEL_TEST  (Sharpe 0, DD 0%)          | [Ø] Knowledge Graph is empty.                      |
| - EXP_BENCH_INTEL (Sharpe 0, DD 0%)          |                                                    |
+---------------------------------------------------------------------------------------------------+
```

### Informational Sections (Read-Only)
* **Live System Banner:** Displays WebSocket connection status, current Director finite state machine state, CPU and RAM utilization, and background job queue depth.
* **8 Metric Stat Cards:**
  * `DATASETS`: Number of registered Parquet datasets in the catalog.
  * `EXPERIMENTS`: Total completed experiments recorded in the catalog.
  * `FINDINGS`: Total verified empirical findings stored in the Knowledge Graph.
  * `RUNNING JOBS`: Active execution threads currently calculating simulations or sweeps.
  * `AVG DSR`: Mean Deflated Sharpe Ratio probability across catalog experiments.
  * `AVG SHARPE`: Mean annualized Sharpe ratio across catalog experiments.
  * `BEST STRATEGY`: Top-performing strategy name and its highest recorded Sharpe.
  * `LATEST DATASET`: Most recently registered dataset symbol.
* **Monochrome Diagnostic Sparklines:** Visual representation of experiment success rate, run counts, validation pass rate, and storage growth over time.
* **Recent Experiments List:** Quick overview of the latest experiment IDs, symbols, Sharpe ratios, and drawdowns.

### Action Controls
* `[ IMPORT DATASET ]`: Quick shortcut taking you directly to Dataset Management import.
* `[ + NEW RESEARCH ]`: Quick shortcut opening the Research Workspace configuration screen.
* `[ RUN CAMPAIGN ]`: Opens the Campaign Manager for multi-trial sweeps.
* `[ OPEN REPORTS ]`: Opens the Report Viewer to inspect generated HTML tearsheets.

---

## 6. Top Bar

The top bar is permanently visible across all screens in ATHENA:

```text
ATHENA | Quantitative Research Workspace | v2.0.0        DATASET [ None Selected ]  DIRECTOR [ IDLE ]  WS [●] CONNECTED  Search Ctrl+K  ?
```

### What Each Indicator Means

1. **`ATHENA | Quantitative Research Workspace | v2.0.0`**: Confirms you are running the v2.0.0 production workspace release.
2. **`DATASET [ None Selected ]`**:
   * Shows which dataset is currently active in your session.
   * **"None Selected" is NOT an error.** It simply means you haven't clicked `Set Active` on a dataset yet. When selected, it displays the active dataset symbol (e.g. `USDJPY` or `XAUUSD`).
3. **`DIRECTOR [ IDLE ]`**:
   * Displays the current state of the Autonomous Research Director.
   * **"IDLE" is NOT an error.** It means the Director engine is standing by, ready for your commands, and not currently running background research.
4. **`WS [●] CONNECTED`**:
   * Indicates real-time WebSocket connectivity to `/ws/events`.
   * A solid dot means the browser is actively receiving background execution telemetry. If it ever displays `DISCONNECTED`, your server has stopped or restarted.
5. **`Search Ctrl+K`**:
   * Clicking this (or pressing `Ctrl + K`) opens the Command Palette, allowing you to instantly search datasets, experiments, or jump to any page.
6. **`?`**:
   * Opens the Keyboard Shortcuts & Navigation Guide.

---

## 7. Sidebar Navigation

The left sidebar is organized into 4 numbered institutional functional sections:

| # | Page Name | Route | Primary Purpose | When to Use It | State Impact | Safety Mode |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **01** | **Dashboard Home** | `#/` | Central overview of research activity & health. | First screen on launch; periodic status checks. | None (Viewing). | Safe / Read-Only |
| **02** | **Research Workspace** | `#/research` | Configure and run single research experiments. | When testing a specific hypothesis or strategy. | Can launch experiment jobs. | Action-Capable |
| **03** | **Experiment Explorer**| `#/experiments` | Search, filter, and inspect past experiment records.| When reviewing completed backtests or comparing runs. | None (Viewing/Inspection). | Safe / Read-Only |
| **04** | **Campaign Manager** | `#/campaigns` | Execute multi-trial parameter sweeps & grids. | When exploring parameter spaces across many trials. | Can dispatch multi-trial sweeps.| Action-Capable |
| **05** | **Dataset Management**| `#/datasets` | Catalog, inspect, import, and delete datasets. | When adding data or verifying market price quality. | Can import or delete datasets. | Action-Capable |
| **06** | **Experiment Timeline**| `#/timeline` | Chronological audit trail of all research events. | When diagnosing when an experiment was executed. | None (Audit review). | Safe / Read-Only |
| **07** | **Knowledge Graph** | `#/graph` | Interactive visual map of research findings. | When analyzing empirical relationships between tests.| None (Exploration). | Safe / Read-Only |
| **08** | **Evidence Browser** | `#/evidence` | Raw indexed evidence records and findings. | When verifying data provenance of a research claim. | None (Evidence lookup). | Safe / Read-Only |
| **09** | **Contradiction Explorer**| `#/contradictions`| Detects conflicting results across experiments. | When a strategy works on one asset but fails on another.| None (Investigative). | Safe / Read-Only |
| **10** | **Report Viewer** | `#/reports` | View interactive HTML research tearsheets. | When reading detailed quantitative performance docs.| None (Report rendering). | Safe / Read-Only |
| **11** | **Comparison Matrix** | `#/comparison` | Side-by-side metric comparison across runs. | When choosing between candidate strategy models. | None (Comparative). | Safe / Read-Only |
| **12** | **Scientist Chat** | `#/scientist` | AI-assisted hypothesis suggestions & reasoning. | When brainstorming new research angles or reviewing. | Can draft research proposals. | Action-Capable |
| **13** | **Director Dashboard**| `#/director` | Autonomous research lifecycle controller. | When supervising automated research roadmaps. | Can trigger roadmap planning. | Action-Capable |
| **14** | **Research Roadmap** | `#/roadmap` | Weekly planned quantitative research milestones. | When planning future research campaigns. | None (Milestone review). | Safe / Read-Only |
| **15** | **Artifact Inspector**| `#/artifacts` | Checksum & storage integrity viewer for files. | When validating that raw output files are uncorrupted.| None (Integrity review). | Safe / Read-Only |
| **16** | **Live Monitoring** | `#/progress` | Real-time event and thread execution stream. | When watching a long simulation or sweep execute. | None (Live stream). | Safe / Read-Only |

---

## 8. Dataset Management

Dataset Management (`#/datasets`) is the foundation of ATHENA. Quantitative research is only as good as the data fed into it.

```text
+---------------------------------------------------------------------------------------------------+
| [//] Interactive Dataset Management Workspace                        [ + IMPORT CSV ] [ REFRESH ] |
+---------------------------------------------------------------------------------------------------+
| TOTAL DATASETS: 24 | HEALTHY: 24 | AVG HEALTH: 99.3 | TOTAL ROWS: 7,801,942 | STORAGE: 581.34 MB  |
+---------------------------------------------------------------------------------------------------+
| [ Search dataset ID, symbol, broker, tags... ]   [All Assets v] [All Symbols v] [All Timeframes v]|
+---------------------------------------------------------------------------------------------------+
| [CATALOG] REGISTERED DATASETS  24      [ Target Corpus Matrix (24/24) ] | [INSPECTOR]             |
|                                                                         | DS_000001 (XAUUSD 1m)   |
| +---------------------------------------------------------------------+ | Asset Class: metals     |
| | DS_000001  [✓] AVAILABLE  [✓] RESEARCH ELIGIBLE      98.5 EXCELLENT | | Rows: 3,489,299         |
| | XAUUSD (1m)                                                         | | Health: 98.5 / 100      |
| | Asset: metals   Rows: 3,489,299   Imported: 9/6/2026                | |                         |
| | [ Set Active ]                     [ Inspect ] [x]                  | | [ Overview ] [ Preview ]|
+---------------------------------------------------------------------------------------------------+
```

### Key Dataset Terms
* **Dataset ID:** A unique, immutable identifier assigned upon import (e.g. `DS_000001`).
* **Symbol:** The market instrument ticker (e.g. `XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`).
* **Timeframe:** The aggregation interval of each OHLC bar (e.g. `1m`, `5m`, `15m`, `1h`, `4h`, `1d`).
* **Asset Class:** The economic category (`metals`, `forex`, `crypto`, `indices`).
* **Row Count:** The total number of valid price bars contained in the dataset.
* **Health Score:** A deterministic score from 0.0 to 100.0 computed by checking timestamp monotonicity, zero-volume bars, duplicate timestamps, and price integrity. Scores $\ge 90$ are classified as `EXCELLENT`.
* **Availability:** Physical file status on disk. `AVAILABLE` means the Parquet file exists and is non-empty.
* **Research Eligibility:** A boolean gate (`[✓] RESEARCH ELIGIBLE`). Datasets that fail validation or have corrupted bars are flagged `[!] INELIGIBLE` and blocked from research.
* **Active Dataset:** The dataset currently selected by the operator to be used as default input for simulations.

### The Authoritative Target Corpus (24/24)
ATHENA's historical market corpus consists of **24 intended cells** across 4 primary instruments and 6 timeframes:
* **XAUUSD (Gold):** `1m`, `5m`, `15m`, `1h`, `4h`, `1d` (6 datasets)
* **EURUSD (Euro / US Dollar):** `1m`, `5m`, `15m`, `1h`, `4h`, `1d` (6 datasets)
* **GBPUSD (British Pound / US Dollar):** `1m`, `5m`, `15m`, `1h`, `4h`, `1d` (6 datasets)
* **USDJPY (US Dollar / Japanese Yen):** `1m`, `5m`, `15m`, `1h`, `4h`, `1d` (6 datasets)

**Current Status:** `24/24 Available` (100% complete, 0 unavailable, 0 invalid).

### Operator Rules for Datasets:
1. **Never Manually Edit Parquet Files:** All `.parquet` files are protected by SHA-256 hashes recorded in the catalog registry. Modifying a file causes hash verification to fail, immediately disabling the dataset.
2. **Fail-Closed Gate:** If a dataset is missing, empty, or unverified, ATHENA immediately halts research execution with a `DatasetUnavailableError` rather than proceeding with incomplete data.

---

## 9. Understanding Timeframes

ATHENA supports six discrete bar timeframes. Understanding their roles is critical for designing multi-timeframe strategies:

```text
Macro Context Timeframes:      [ D1: Daily ]      → Broad daily market trend & regime
                               [ H4: 4-Hour ]     → Key support, resistance, liquidity levels
Intermediate Structure:        [ H1: 1-Hour ]     → Intraday session bias & swing structure
                               [ M15: 15-Minute ] → Short-term structure & session breaks
Execution Timeframes:          [ M5: 5-Minute ]   → Tactical entry patterns & engulfing candles
                               [ M1: 1-Minute ]   → Microstructure & high-resolution execution
```

### Why Timeframe Matters
* **Noise vs. Signal:** Lower timeframes (`1m`, `5m`) have significantly higher noise, wider relative bid-ask spreads, and lower signal-to-noise ratios. Higher timeframes (`4h`, `1d`) have stronger persistence but provide fewer trade occurrences.
* **Multi-Timeframe Architecture:** Professional quantitative research frequently uses a **higher timeframe for context/conditioning** and a **lower timeframe for tactical execution**.
* *Future Research Example (Strategy S001):* Uses `H4` bars to identify liquidity sweeps outside session extremes, and `M5` bars to detect engulfing confirmation candles for entry. *(Note: S001 is a specification only and has not yet been executed).*

---

## 10. Research Workspace

The **Research Workspace** (`#/research`) is where you configure, validate, and execute individual research experiments.

```text
+---------------------------------------------------------------------------------------------------+
| [//] Research Workspace                                          [ Sprint 2 Part 2 (Real Engine) ]|
+---------------------------------------------------------------------------------------------------+
| 1. Research Question & Hypothesis                                                                 |
|    "Does ATR volatility filtering improve London Breakout expectancy on EURUSD M5?"               |
|                                                                                                   |
| 2. Target Market Dataset                                                       24 datasets ready  |
|    [ DS_000008 - EURUSD (5m)                                                                   v]|
|                                                                                                   |
| 3. Quantitative Strategy                                                    2 strategies registered|
|    [ MeanReversionStrategy                                                                     v]|
|                                                                                                   |
| 4. Statistical Validation Pipeline                                                                |
|    [X] Walk Forward             [X] CPCV                     [X] Monte Carlo                      |
|                                                                                                   |
| 5. Experiment Compute Budget                                                                      |
|    Max Experiments: [ 10 ]      Max Runtime: [ 3600 ]s       Random Seed: [ 42 ]   Priority: [NORM]|
|                                                                                                   |
| 6. Strategy Parameter Ranges                                                                      |
|    entry_threshold:  Min [ 1.5 ]  Max [ 2.5 ]  Step [ 0.5 ]  Default [ 2.0 ]                      |
|    zscore_window:    Min [ 10  ]  Max [ 30  ]  Step [ 10  ]  Default [ 20  ]                      |
|                                                                                                   |
|    +----------------------------------------+                                                     |
|    | [ EXECUTE RESEARCH RUN ]               |                                                     |
|    | [ Validate Config ]    [ Save Draft ]  |                                                     |
|    +----------------------------------------+                                                     |
+---------------------------------------------------------------------------------------------------+
```

### Field-by-Field Operator Guide

1. **Research Question & Hypothesis:**
   * *What it is:* The formal inquiry you are investigating.
   * *Why it matters:* Must be at least 5 characters long. ATHENA enforces that every test begins with a stated question to prevent aimless data dredging.
   * *If wrong:* The validation engine will reject the configuration.
2. **Target Market Dataset:**
   * *What it is:* The Parquet dataset providing price bars.
   * *Why it matters:* Selects the asset and timeframe. Must be `AVAILABLE` and `RESEARCH ELIGIBLE`.
3. **Quantitative Strategy:**
   * *What it is:* The algorithm implementing the trade logic from the Strategy Registry.
   * *Current Options:* `MeanReversionStrategy`, `TrendFollowingStrategy`.
4. **Statistical Validation Pipeline:**
   * *Walk Forward:* Tests whether parameter profitability survives chronological shifts across time.
   * *CPCV:* Splits historical data into combinatorial slices to test path dependency and overfitting.
   * *Monte Carlo:* Shuffles trade return sequences to calculate drawdown distributions under worst-case sequencing.
5. **Compute Budget:**
   * *Max Experiments:* Limits the number of trials. Prevents accidental infinite sweeps.
   * *Max Runtime (s):* Safety timeout killing jobs that run too long.
   * *Random Seed:* Ensures that any pseudo-random operations (like Monte Carlo) produce identical, bitwise-reproducible outputs every time you run them.
6. **Parameter Ranges:**
   * Allows setting minimum, maximum, and step increments for each strategy parameter to test sensitivity.

### Difference Between Configuration, Execution, and Validation
* **Configuration:** Setting the question, choosing data, and specifying parameter values (Zero risk, edits in browser).
* **Execution:** Running historical price bars through the strategy code to produce a trade log (Simulation on historical data).
* **Validation:** Submitting the resulting trade log to statistical significance tests (Determining if results are real or fluke).

---

## 11. Strategies

A **Strategy** in ATHENA is a pure mathematical model implementing the `AbstractStrategy` base class.

### Core Strategy Responsibilities:
1. **Feature Ingestion:** Reading required columns from the `FeatureMatrix`.
2. **Signal Generation:** Converting features into a directional forecast.
3. **Weight Computation:** Producing target portfolio allocations between `-1.0` (100% short) and `+1.0` (100% long). A weight of `0.0` means cash/neutral.
4. **Execution Assumptions:** Applying defined transaction friction (spread, commission, and slippage).

### Strategy Registry (`STRATEGY_REGISTRY`)
ATHENA loads strategies through an internal registry. The current core platform includes:
* **`MeanReversionStrategy`**: Evaluates rolling price Z-scores against entry thresholds; opens mean-reverting positions when extremes are touched and closes them upon reversion to the mean.
* **`TrendFollowingStrategy`**: Evaluates trend direction using fractionally differenced series or moving momentum; maintains long exposure during positive regimes and short exposure during negative regimes.

> [!NOTE]
> Future strategies (including **S001**) will be registered into this same registry once formally implemented. S001 is not yet implemented.

---

## 12. Features

In quantitative finance, conflating raw data, features, and signals is a fatal mistake. ATHENA strictly enforces their separation:

```text
[ RAW DATA ]    →    [ FEATURE ]    →    [ SIGNAL ]    →    [ POSITION ]
Open, High,          Rolling Vol,        Long Bias          Allocate
Low, Close,          Z-Score,            (+1.0 / -1.0)      0.5 Units
Volume               FracDiff
```

1. **Raw Market Data:** Unprocessed OHLCV bars stored directly in Parquet format.
2. **Features:** Mathematical transforms computed from raw data across a lookback window (e.g. 20-bar volatility, 50-bar fractional difference). Features must be stationary and have zero look-ahead bias.
3. **Signals:** The strategy's decision output based on the feature value (e.g. "If Z-score > 2.0, signal = Short").
4. **Positions:** The actual unit holdings after applying risk sizing and capital allocation.

### Standard ATHENA Feature Transformers:
* `FractionalDiffTransformer`: Computes fractionally differenced series to achieve stationarity while preserving long-term memory.
* `RollingVolatilityTransformer`: Computes rolling standard deviation of log returns.
* `RollingZScoreTransformer`: Computes rolling mean and standard deviation to standardize price deviation.
* `LogReturnsTransformer`: Computes continuously compounded period returns.

---

## 13. Experiments

An **Experiment** is the immutable atomic unit of research in ATHENA. 

Every experiment packages:
* **Unique Experiment ID:** E.g., `EXP_20260920_001`.
* **Code & Schema Version:** E.g., `v2.0.0`.
* **Dataset Fingerprint:** SHA256 content hash of the exact Parquet table used.
* **Parameter Configuration:** Exact parameters tested.
* **Execution Telemetry:** Elapsed time, bar count, trade count.
* **Simulation Tables:** Parquet tables of the equity curve, executed trades, and positions.
* **Statistical Validation Record:** PSR, DSR, $p$-value, and significance decision.
* **Generated Artifacts:** Checksummed tearsheet HTML and JSON metadata.

### Experiment Lifecycle States
* **`PENDING`**: Configured and queued, waiting for runner thread allocation.
* **`RUNNING`**: Actively simulating bars and computing features.
* **`COMPLETED`**: Finished successfully; all metrics and artifacts stored.
* **`FAILED`**: Halted due to an error (missing data, calculation error, timeout).
* **`SKIPPED`**: Omitted by the orchestrator due to duplicate parameter fingerprinting.

---

## 14. Running Research: Step-by-Step Procedure

Follow these 13 steps whenever you conduct research in ATHENA:

1. **Formulate Question:** Write down a single, clear question (e.g. "Does 20-period Z-score mean reversion produce positive returns on USDJPY 5m?").
2. **Select Dataset:** In `05 Dataset Management`, click `Set Active` on the target dataset (e.g. `DS_000024 USDJPY 5m`).
3. **Open Research Workspace:** Navigate to `02 Research Workspace`.
4. **Enter Hypothesis:** Type your research question into Section 1.
5. **Verify Dataset:** Confirm the active dataset is populated in Section 2.
6. **Choose Strategy:** Select the strategy from the dropdown in Section 3.
7. **Set Parameters:** Specify baseline parameter defaults in Section 6.
8. **Enable Validation:** Ensure `Walk Forward`, `CPCV`, and `Monte Carlo` are checked in Section 4.
9. **Validate Configuration:** Click `[ Validate Config ]`. Look for a green confirmation banner stating the setup is valid.
10. **Execute Research:** Click `[ EXECUTE RESEARCH RUN ]`.
11. **Monitor Progress:** Watch the execution panel display progress from `0%` to `100%`.
12. **Inspect Experiment Results:** Navigate to `03 Experiment Explorer` to review trade count, Sharpe, and drawdown.
13. **Review Statistical Evidence:** Open `10 Report Viewer` to inspect the Deflated Sharpe Ratio (DSR) and verify whether the strategy passed the significance gate.

---

## 15. Human Approval

ATHENA includes an immutable **Human Approval Gate** (`[!] READ-ONLY ENFORCED`) to prevent autonomous agents from running unauthorized research or modifying disk state.

### How the Gate Works
* **Configuration is Free:** You can adjust parameters, type hypotheses, and explore datasets freely.
* **Execution Requires Sign-Off:** When an automated campaign, sweep, or Director workflow is proposed, ATHENA halts at the `AWAITING_HUMAN_APPROVAL` state.
* **The Approval Modal:** A sharp modal pops up asking for explicit confirmation. You must click `[ APPROVE SIGN-OFF ]` before the engine allocates compute or writes records to disk.

---

## 16. Campaign Manager

The **Campaign Manager** (`#/campaigns`) orchestrates multi-experiment hyperparameter sweeps (Grid or Random search).

### Experiment vs. Campaign
* **Experiment:** A single run evaluating one set of parameters.
* **Campaign:** A collection of 10 to 500 individual experimental trials exploring a parameter grid.

> [!WARNING]
> **DO NOT USE CAMPAIGNS CASUALLY.**
> Every trial you run in a campaign increases the **multiple-testing penalty**. If you test 500 parameter combinations, your peak Sharpe ratio might look high purely by chance. ATHENA's Deflated Sharpe Ratio (DSR) tracks total trials ($N$) and will penalize the result heavily. Always start with a single pre-registered baseline experiment before running a campaign!

---

## 17. Experiment Timeline

The **Experiment Timeline** (`#/timeline`) displays a chronological audit trail of all research activity.

Use the timeline to answer:
* *When was this experiment run?*
* *What configuration was active at that timestamp?*
* *Did an earlier run on the same dataset produce conflicting evidence?*

---

## 18. Results: How to Read an Experiment Result

Never judge an experiment solely by its gross profit or win rate. Follow this 12-point inspection order:

1. **Completion Check:** Did the simulation finish cleanly without errors or aborted bars?
2. **Trade Count Check:** Are there enough trades ($\ge 100$) for statistical validity? Fewer than 30 trades is statistically meaningless.
3. **Period Coverage:** Did the test span both trending and range-bound market regimes?
4. **Friction Impact:** Compare gross profit to net profit. Did spreads and commissions eat up the edge?
5. **Max Drawdown:** Did the strategy experience deep, prolonged equity drawdowns?
6. **Expectancy:** Is the average expected return per trade comfortably positive after fees?
7. **Profit Factor:** Is total gross profits divided by total gross losses $\ge 1.3$?
8. **Sharpe Ratio:** Is the annualized risk-adjusted return attractive ($\ge 1.0$)?
9. **Sortino Ratio:** Does the strategy penalize downside volatility while ignoring upside volatility?
10. **Deflated Sharpe Ratio (DSR):** Is DSR $> 0.95$? This tells you whether the Sharpe ratio is statistically significant after accounting for multiple trials.
11. **CPCV Stability:** Did the strategy survive different combinatorial historical paths, or did it fail on specific test folds?
12. **Out-of-Sample Performance:** Did performance hold up in the untouched test period?

---

## 19. Core Metrics

| Metric | Simple Definition | What It Tells You | What It Does NOT Tell You |
| :--- | :--- | :--- | :--- |
| **Trade Count** | Total completed round-turn trades. | Sample size for statistical confidence. | Whether the strategy is profitable. |
| **Win Rate** | Percentage of trades with positive PnL. | Trade outcome frequency. | Expected value. *(A 90% win rate can go bankrupt if average loss is 20x average win).* |
| **Average Trade** | Mean dollar/pip return across all trades. | Average return per execution. | Variance or distribution of outcomes. |
| **Expectancy** | $(Win\% \times AvgWin) - (Loss\% \times AvgLoss)$. | Average mathematical edge per trade after friction. | Historical drawdown duration. |
| **Profit Factor** | Gross Profits / Gross Losses. | Ratio of dollars won to dollars lost. Values $> 1.5$ indicate healthy edge. | Stability over time or equity curve smoothness. |
| **Sharpe Ratio** | Mean excess return divided by return standard deviation (annualized). | Efficiency of returns relative to total volatility. | Skewness, fat-tail risk, or multiple-testing bias. |
| **Sortino Ratio** | Mean excess return divided by *downside* deviation only. | Performance penalizing only negative volatility. | Behavior during long flat periods. |
| **Maximum Drawdown**| Largest peak-to-trough drop in equity (as %). | Worst-case historical capital reduction. | Probability of worse drawdowns in the future. |
| **Calmar Ratio** | Annualized return divided by Maximum Drawdown. | Return generated per unit of peak historical drawdown pain. | Performance across short time horizons. |
| **Exposure %** | Percentage of time capital was actively in the market. | Capital efficiency and market risk duration. | Quality of entries. |
| **Consecutive Losses**| Longest consecutive streak of losing trades. | Psychological and risk-management stress limit. | Average loss magnitude. |
| **PSR** | Probabilistic Sharpe Ratio score in `[0.0, 1.0]`. | Probability that strategy Sharpe exceeds benchmark Sharpe, adjusted for skew & kurtosis. | Multiple-testing inflation from running many parameter sweeps. |
| **DSR** | Deflated Sharpe Ratio probability score in `[0.0, 1.0]`. | Probability that strategy Sharpe exceeds the expected maximum Sharpe of $N$ random trials. | It is **NOT** a Sharpe ratio value; it is a significance probability score! |

---

## 20. Statistical Validation

The core mission of ATHENA is **falsification**. In science, we do not try to "prove" a strategy works; we attempt to falsify the **Null Hypothesis ($H_0$)**:

* **$H_0$ (Null Hypothesis):** The strategy's observed returns are indistinguishable from random noise, lucky sequencing, or parameter curve-fitting.
* **$H_1$ (Alternative Hypothesis):** The strategy produces genuine risk-adjusted excess returns that cannot be explained by random luck.

ATHENA requires a Deflated Sharpe Ratio probability **$\text{DSR} \ge 0.95$** (equivalent to $p \le 0.05$) to reject the null hypothesis and declare an experiment statistically significant.

---

## 21. Multiple Testing

If you test 1 strategy once on historical data, a Sharpe ratio of 1.5 might look very impressive.

However, if you test **100 variations** of that strategy with different moving averages, stops, and filters, you are practically guaranteed to find one variation with a Sharpe of 1.5 **purely by random luck**. Selecting that best variation and pretending it has an edge is called **Selection Bias** or **P-Hacking**.

### How ATHENA Protects You:
* ATHENA tracks the total number of parameter trials ($N$) executed in campaigns.
* ATHENA applies Bailey & López de Prado's Deflated Sharpe Ratio (DSR) equation. As $N$ increases, the hurdle required to pass statistical significance automatically rises.

---

## 22. Out-of-Sample Research

To verify that a strategy has learned general market behavior rather than memorizing historical noise, data is partitioned into distinct periods:

```text
|<------------------------- TOTAL HISTORICAL DATA ------------------------->|
| [ IN-SAMPLE (IS): 70% ]           | [ OUT-OF-SAMPLE (OOS): 15% ] | [ HOLDOUT: 15% ] |
| (Hypothesis & Optimization)       | (Model Selection & Tuning)   | (Final Check)    |
```

* **In-Sample (IS):** Used to explore features, formulate hypotheses, and select initial parameters.
* **Out-of-Sample (OOS):** Used to verify whether parameters continue to perform on unseen market periods.
* **Holdout:** A strictly sealed dataset slice that is never touched during research. It is examined only once as a final verification before any strategy is considered for promotion.

---

## 23. CPCV (Combinatorial Purged Cross-Validation)

Traditional $k$-fold cross-validation is fatally flawed in financial time-series because it leaks information across adjacent time bars through autocorrelation and serial correlation.

**CPCV solves this by:**
1. Splitting the dataset into $N$ chronological groups.
2. Generating all combinations of $k$ test groups against $N-k$ train groups.
3. **Purging:** Removing training observations immediately prior to test groups to prevent overlap.
4. **Embargoing:** Removing training observations immediately following test groups to account for serial correlation and long memory.
5. Generating hundreds of distinct historical return paths to test whether performance depends on an arbitrary sequence of events.

---

## 24. Walk-Forward Analysis

Walk-Forward analysis tests whether a strategy's parameters adapt to changing market conditions over time:

```text
Window 1: [ Train: 2021-2022 ] → [ Test: Q1 2023 ]
Window 2:         [ Train: 2021-mid-2022 ] → [ Test: Q2 2023 ]
Window 3:                 [ Train: 2022-2023 ] → [ Test: Q3 2023 ]
```

* The model trains on a rolling historical window and tests on the next forward slice.
* The test window moves forward repeatedly across history.
* All out-of-sample test slices are concatenated to form a composite walk-forward equity curve. If this curve collapses, the strategy is overfitted.

---

## 25. Reports

ATHENA features a standalone, zero-dependency reporting engine that emits complete HTML **TearSheets** (`#/reports`).

### What an ATHENA Report Contains:
1. **Executive Metadata:** Experiment ID, timestamp, git commit SHA, author, dataset checksum.
2. **Key Metric Summary Table:** Sharpe, Sortino, Calmar, Max Drawdown, Expectancy, Win Rate, Profit Factor.
3. **Diagnostic Vector Charts (Pure SVG):**
   * Cumulative Equity Curve with Drawdown Under-water chart.
   * Monthly & Annual Returns Heatmap.
   * Rolling Sharpe Ratio (6-month rolling window).
   * Trade PnL Distribution histogram.
   * Walk-Forward sub-period stability plots.
   * CPCV Path dispersion fan chart.
   * Monte Carlo 95% confidence interval cone.
   * DSR Statistical Significance Gauge.
4. **Statistical Significance Verdict:** Explicit declaration whether $H_0$ was rejected or retained.

---

## 26. Evidence Browser

The **Evidence Browser** (`#/evidence`) indexes all verifiable facts generated across all runs:
* Stores exact numerical findings separate from human interpretations.
* Each evidence record points to the exact experiment ID and output artifact where the fact was established.
* Serves as the ground-truth repository that prevents the research team from forgetting failed experiments.

---

## 27. Knowledge Graph

The **Knowledge Graph** (`#/graph`) is an interactive visual representation of ATHENA's evolving quantitative memory.

* **Nodes:** Datasets, Strategies, Experiments, and Empirical Findings.
* **Edges (Relationships):**
  * `SUPPORTS`: Experiment confirms an earlier finding.
  * `CONTRADICTS`: Experiment produces evidence opposing an earlier finding.
  * `EXTENDS`: Experiment evaluates a variation of a prior hypothesis.
  * `DERIVED_FROM`: Evidence traces directly to a specific dataset and code version.

Use the Knowledge Graph to see the big picture of your research and identify gaps where more testing is needed.

---

## 28. Contradiction Explorer

In quantitative research, **contradictions are valuable discoveries**, not system bugs.

The **Contradiction Explorer** (`#/contradictions`) automatically flags when:
* A strategy performs with Sharpe $> 1.5$ on `EURUSD 5m` but Sharpe $< 0.0$ on `GBPUSD 5m`.
* A strategy succeeds during high-volatility regimes (2020) but fails during low-volatility regimes (2017).

Investigating contradictions helps you discover the true underlying market mechanism driving performance.

---

## 29. Scientist Chat

**Scientist Chat** (`#/scientist`) is an AI-assisted research collaborator.

```text
[ OPERATOR ] ──> Asks research question or seeks analysis
                       │
                       ▼
[ EVIDENCE BUNDLE ] ──> Extracts ONLY verified facts from Knowledge Graph & Catalog
                       │
                       ▼
[ LLM REASONER ] ───> Proposes hypothesis or analyzes contradictions
                       │
                       ▼
[ CITATION VALIDATOR ] > Verifies every claim against the Evidence Bundle
                       │
                       ▼
[ RESEARCH PROPOSAL ] ─> Emits ValidatedResearchProposal (Halts for Human Approval)
```

### Critical Scientist Rules:
1. **Evidence Grounding:** The Scientist cannot hallucinate facts. It receives a strictly scoped `EvidenceBundle` containing verified platform findings.
2. **Deterministic Citation Gate:** If the Scientist makes a factual claim that cannot be cited directly to an experiment ID in the bundle, the proposal is rejected.
3. **LLM Output is NOT Evidence:** Text generated by an LLM is **never** empirical proof. Only backtest simulations against registered Parquet datasets constitute empirical evidence.

---

## 30. Director

The **Autonomous Research Director** (`#/director`) is a state-machine supervisor that coordinates multi-step research roadmaps.

### Lifecycle States:
* `IDLE`: Standing by.
* `MONITORING`: Observing completed experiments and catalog changes.
* `EVALUATING_GAPS`: Identifying untested corpus cells or unverified parameters.
* `ALLOCATING_COMPUTE`: Checking CPU threads and memory limits.
* `PLANNING_ROADMAP`: Drafting a multi-experiment research campaign.
* `AWAITING_HUMAN_APPROVAL`: **Halts execution** and prompts the operator for sign-off.
* `DISPATCHING_CAMPAIGNS`: Spawning simulation jobs across runner threads.
* `SUPERVISING_EXECUTION`: Tracking progress and enforcing timeout limits.
* `AUDITING_PAUSED`: Pausing execution if consecutive failures exceed safety thresholds.

---

## 31. Artifacts

An **Artifact** is any permanent file generated by an experiment:
* Diagnostic Tearsheet (`.html`)
* Equity curve and trade logs (`.parquet`)
* Validation metadata (`.json`)
* Vector charts (`.svg`)

Every artifact is fingerprinted with a SHA-256 cryptographic checksum stored in `artifacts_manifest.json`. The **Artifact Inspector** (`#/artifacts`) lets you verify that no file has been altered or corrupted.

---

## 32. Live Monitoring

The **Live Monitoring** page (`#/progress`) displays real-time execution telemetry:
* Shows active compute worker threads.
* Displays live simulation progress percentages.
* Streams execution log messages from the runner engine.

> [!IMPORTANT]
> **REMINDER:** Live Monitoring displays the execution of **historical research simulations** on your local machine. It does **NOT** monitor live market orders or live broker accounts.

---

## 33. Research Safety: Things ATHENA Will NOT Do

To maintain scientific integrity and prevent capital destruction, ATHENA has strict architectural guardrails:

1. **NO Broker Order Routing:** There is zero code in ATHENA capable of submitting orders to any broker, exchange, or liquidity provider.
2. **NO Live Trading Accounts:** ATHENA cannot connect to live or prop-firm trading accounts.
3. **NO Silent Error Swallowing:** If data is missing or calculations fail, ATHENA fails closed with explicit context-wrapped exceptions. It never silently substitutes fake data.
4. **NO Synthetic Production Data:** Production research must use real, historical MT5 market data. Synthetic fixtures are restricted strictly to unit test suites (`tests/unit/`).
5. **NO Bypassing Eligibility:** Datasets with health scores $< 75$ or corrupted bars are locked out of research execution.
6. **NO Future Data Access:** Feature transformers and backtesting engines are strictly audited to guarantee that bar $t$ cannot observe price or volume at bar $t+1$.

---

## 34. A Complete Example Workflow

Here is a practical walkthrough of how an operator conducts research in ATHENA:

```text
Step 1: FORMULATE QUESTION
"Does 20-period rolling Z-score mean reversion on XAUUSD M5 generate an
annualized Sharpe ratio > 1.0 with DSR > 0.95 under 1.5-pip spread friction?"
  │
Step 2: SELECT DATASET
Open #/datasets -> Select DS_000002 (XAUUSD 5m, 698,442 rows) -> Click [ Set Active ].
  │
Step 3: CONFIGURE WORKSPACE
Open #/research:
- Question: "Testing XAUUSD M5 Z-score mean reversion"
- Dataset: DS_000002
- Strategy: MeanReversionStrategy
- Parameters: entry_threshold = 2.0, zscore_window = 20
- Validation: [X] Walk Forward, [X] CPCV, [X] Monte Carlo
  │
Step 4: VALIDATE CONFIG
Click [ Validate Config ] -> Confirm "Configuration is valid" banner.
  │
Step 5: EXECUTE EXPERIMENT
Click [ EXECUTE RESEARCH RUN ] -> Progress reaches 100%.
  │
Step 6: REVIEW EXPERIMENT METRICS
Open #/experiments -> Inspect EXP_20260923_001:
- Trades: 420
- Win Rate: 58.2%
- Profit Factor: 1.34
- Max Drawdown: 8.4%
- Sharpe Ratio: 1.12
  │
Step 7: CHECK STATISTICAL VALIDATION
Open #/reports -> Inspect TearSheet:
- PSR = 0.91
- DSR = 0.84  (Below 0.95 threshold!)
  │
Step 8: RESEARCH DECISION
The strategy had an attractive Sharpe (1.12), but DSR (0.84) reveals insufficient
evidence to reject the null hypothesis after accounting for data variance.
DECISION: Retain Null Hypothesis (H0). Do not optimize parameters. Investigate regime sensitivity.
```

---

## 35. Preparing for S001 (First Real Strategy)

ATHENA's next major research milestone is **Strategy S001**.

### What S001 Is:
* **Hypothesis Source:** Multi-timeframe liquidity sweep model (inspired by YouTube market structure concepts).
* **Research Question:** "Does an H4 liquidity sweep followed by an M5 engulfing confirmation produce statistically meaningful risk-adjusted returns at a fixed 1:2 reward-to-risk ratio across ATHENA's FX/Gold corpus?"
* **Structure:**
  * *H4 Context:* Sweeps of previous 4-hour highs or lows outside session ranges.
  * *M5 Execution:* Closed engulfing candle confirming reversal.
  * *Fixed Risk-to-Reward:* Exactly 1.0 unit of risk for 2.0 units of target reward (1:2 RR).
* **Planned Research Phases:**
  * *B0 Baseline:* Evaluate on `XAUUSD M5` (DS_000002) with frozen parameters.
  * *B1 Cross-Asset Validation:* Test unchanged baseline across `EURUSD`, `GBPUSD`, and `USDJPY`.

> [!IMPORTANT]
> **CURRENT STATUS OF S001:**
> * S001 is a **frozen research specification**.
> * S001 has **NOT** yet been implemented in code.
> * S001 has **NOT** yet been backtested.
> * The YouTube-reported "48.6% win rate" is a marketing claim, **NOT** ATHENA scientific evidence. ATHENA will evaluate S001 objectively only when authorized.

---

## 36. How to Read a Bad Result

In scientific research, a "bad" result is a successful test: it protected you from trading an unprofitable strategy. Here is how to diagnose common failure patterns:

1. **High Win Rate, Negative Expectancy:**
   * *Symptom:* Win rate is 75%, but total PnL is negative.
   * *Diagnosis:* Asymmetric risk. The strategy wins small amounts frequently but suffers massive, catastrophic losses when it loses.
2. **Low Win Rate, Positive Expectancy:**
   * *Symptom:* Win rate is only 38%, but equity curve trends upward with Sharpe 1.4.
   * *Diagnosis:* Sound trend-following mechanics. Losses are cut quickly at 1 unit, and winners run to 3 or 4 units.
3. **Attractive Sharpe, Low DSR:**
   * *Symptom:* Sharpe ratio is 1.6, but DSR is 0.42.
   * *Diagnosis:* Multiple-testing overfitting. The strategy was selected as the best among many variations; its performance is consistent with random chance.
4. **Great In-Sample, Collapsing Out-of-Sample:**
   * *Symptom:* Equity curve is smooth until the OOS cutoff date, then flatlines or drops.
   * *Diagnosis:* Curve-fitting. The strategy memorized historical noise rather than learning a durable market anomaly.

---

## 37. How to Decide What to Do Next

Use this decision tree after completing any experiment:

```text
                      [ EXPERIMENT COMPLETED ]
                                 │
                 Did the run complete without errors?
                                 │
                 ├── NO ──> Fix data/config -> Re-run
                 │
                YES
                 │
                 ▼
       Is Trade Count >= 100 and DSR >= 0.95?
                 │
                 ├── NO ──> Insufficient statistical evidence.
                 │          DO NOT optimize immediately.
                 │          Investigate regime failure or market friction.
                 │
                YES
                 │
                 ▼
      Does Out-of-Sample (OOS) performance survive?
                 │
                 ├── NO ──> Overfitted to In-Sample data.
                 │          Discard or fundamentally reformulate hypothesis.
                 │
                YES
                 │
                 ▼
     Does Walk-Forward & CPCV show path stability?
                 │
                 ├── NO ──> Vulnerable to regime shift or path dependency.
                 │          Perform regime-specific analysis.
                 │
                YES
                 │
                 ▼
    [ CANDIDATE ALPHA EDGE VALIDATED ]
    Proceed to Cross-Asset Testing & Paper Tracking.
```

---

## 38. Troubleshooting

| Symptom | First Check | Second Check | Safe Operator Action | What NOT To Do |
| :--- | :--- | :--- | :--- | :--- |
| **ATHENA does not start** | Terminal open at `D:\Athena`? | Virtual environment activated? | Re-run `.\.venv312\Scripts\Activate.ps1` and launch Uvicorn. | Do not install packages outside `.venv312`. |
| **Port 8000 already in use** | Is another Uvicorn instance running? | Check `netstat -ano \| findstr 8000` | Terminate the orphan Python process using Task Manager. | Do not change port 8000; workspace assets expect 8000. |
| **Dashboard blank** | Hard-refresh browser (`Ctrl + F5`)? | Check terminal for 500 error. | Clear browser cache and ensure Uvicorn is active. | Do not modify HTML or JS code. |
| **Dataset page empty** | Check catalog count in health API. | Is `datasets/` present on disk? | Click `[ REFRESH ]` on the datasets page. | Do not delete `datasets/registry/`. |
| **Dataset marked unavailable** | Check if file is missing in `datasets/parquet/`. | Check health score in card. | Re-import raw CSV through `[ + IMPORT CSV ]`. | Do not manually copy unhashed Parquet files. |
| **WebSocket disconnected** | Is Uvicorn process still running? | Check browser console messages. | Check that terminal is alive; refresh browser page. | Do not attempt to bypass WebSocket authentication. |
| **Experiment fails** | Is question $\ge 5$ characters? | Is active dataset selected? | Click `[ Validate Config ]` to inspect error messages. | Do not run jobs with unvalidated parameters. |
| **Experiment stuck** | Check `16 Live Monitoring` thread logs. | Has runtime exceeded budget? | Click `Cancel Job` on the execution panel. | Do not abruptly kill PowerShell without trying Cancel. |
| **Approval required** | Is modal open on screen? | Check Director FSM state. | Review request and click `[ APPROVE SIGN-OFF ]`. | Do not bypass the approval gate in code. |
| **No strategy available** | Check `STRATEGY_REGISTRY`. | Did import errors occur on startup? | Verify `MeanReversionStrategy` is registered. | Do not write untyped strategy classes directly. |
| **Report missing** | Did experiment complete 100%? | Check `reports/` folder on disk. | Verify that simulation produced at least 1 trade. | Do not expect reports for runs with 0 trades. |
| **Artifact missing** | Check `artifacts_manifest.json`. | Check SHA256 integrity in `15 Artifact Inspector`. | Re-run the experiment using the identical random seed. | Do not manually edit artifact manifest files. |

---

## 39. Operator Checklist

### Before Research Checklist
- [ ] 1. Formal research question clearly stated in writing.
- [ ] 2. Target dataset verified as `[✓] AVAILABLE` and `[✓] RESEARCH ELIGIBLE`.
- [ ] 3. Date range and timeframe verified appropriate for the hypothesis.
- [ ] 4. Strategy algorithm selected from official registry.
- [ ] 5. Baseline parameters frozen before running.
- [ ] 6. Transaction costs, commissions, and spreads realistically configured.
- [ ] 7. Statistical validation pipeline toggles enabled (Walk-Forward, CPCV, Monte Carlo).
- [ ] 8. Total trial count budget understood (to avoid excessive DSR penalties).
- [ ] 9. Human approval sign-off reviewed and granted.

### After Research Checklist
- [ ] 1. Experiment completed 100% with zero execution exceptions.
- [ ] 2. Trade count verified sufficient ($\ge 100$ trades).
- [ ] 3. Gross profit compared to net profit to verify friction survival.
- [ ] 4. Peak-to-trough Maximum Drawdown inspected and within risk tolerance.
- [ ] 5. Deflated Sharpe Ratio (DSR) inspected: Is $\text{DSR} \ge 0.95$?
- [ ] 6. Out-of-Sample (OOS) equity curve verified stable.
- [ ] 7. CPCV path fan chart inspected for extreme path variance.
- [ ] 8. Monte Carlo 95% worst-case drawdown verified survivable.
- [ ] 9. All generated artifacts and reports cryptographically verified.
- [ ] 10. Clear research decision documented: Retain $H_0$ or Promote to Cross-Asset Testing.

---

## 40. Command Reference

### Starting the Platform
```powershell
cd D:\Athena
.\.venv312\Scripts\Activate.ps1
python -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```

### Checking System Health via Terminal
```powershell
curl.exe -s http://127.0.0.1:8000/api/v1/health
```

### Checking Corpus Manifest Status via Terminal
```powershell
curl.exe -s http://127.0.0.1:8000/api/v1/datasets/corpus
```

### Running Test Verification Suites
```powershell
# Run workspace UI tests
.venv312\Scripts\python.exe -m pytest tests/unit/test_workspace_ui.py tests/unit/test_dataset_workspace.py tests/unit/test_dashboard_workspace.py tests/unit/test_research_workspace.py tests/unit/test_experiments_workspace.py -q

# Run full core research test suite (excluding slow physical corpus & live hardware)
.venv312\Scripts\python.exe -m pytest -m "not corpus and not live_nvidia" -q
```

### Running Static Quality & Lint Gates
```powershell
# Type verification (must return 0 issues across 236 files)
.venv312\Scripts\python.exe -m mypy --strict src/

# Linter verification (must return "All checks passed!")
.venv312\Scripts\python.exe -m ruff check .

# Check git status (must show working tree clean)
git status
```

---

## 41. Architecture at a Glance

```text
+-------------------------------------------------------------------------------+
|                           WEB BROWSER (Client UI)                             |
|       Monochrome Institutional Dashboard, Component Views, Pure SVG Charts    |
+-------------------------------------------------------------------------------+
                                      │ HTTP / WebSocket (Port 8000)
                                      ▼
+-------------------------------------------------------------------------------+
|                       FASTAPI WORKSPACE SERVER (`app.py`)                     |
|           Security Middleware, CORS, Local Loopback Binding (`127.0.0.1`)      |
+-------------------------------------------------------------------------------+
         │                       │                         │
         ▼                       ▼                         ▼
+-----------------+     +-----------------+     +-------------------------------+
| DATASET SERVICE |     | RESEARCH ENGINE |     | AUTONOMOUS DIRECTOR & FSM     |
| Parquet Storage |     | PipelineRunner  |     | Human Approval Gate, Scheduler|
| Health Scorer   |     | SimulationEngine|     | Knowledge Graph, AI Scientist |
+-----------------+     +-----------------+     +-------------------------------+
         │                       │                         │
         ▼                       ▼                         ▼
+-------------------------------------------------------------------------------+
|                       CORE SCIENTIFIC INFRASTRUCTURE                          |
| - Strategy Registry (MeanReversion, TrendFollowing)                           |
| - Feature Engineering (FracDiff, Volatility, Z-Scores)                        |
| - Statistical Validation (PSR, DSR, CPCV, Walk-Forward, Monte Carlo)          |
| - Zero-Dependency Diagnostic Visualizer & HTML TearSheet Generator           |
+-------------------------------------------------------------------------------+
                                      │
                                      ▼
+-------------------------------------------------------------------------------+
|                        IMMUTABLE LOCAL DISK STORAGE                           |
| `datasets/parquet/`   `experiments/`   `reports/`   `artifacts/`              |
| Protected by cryptographic SHA-256 integrity checksums                        |
+-------------------------------------------------------------------------------+
```

---

## 42. Glossary

* **Active Dataset:** The dataset selected in the session to be automatically loaded into new research configurations.
* **Approval Gate:** The security and governance boundary requiring explicit human sign-off before executing campaigns.
* **Artifact:** Any immutable output file generated by research (report, data table, chart, log).
* **Calmar Ratio:** Annualized return divided by maximum historical drawdown.
* **Campaign:** A structured batch of experimental trials exploring hyperparameter variations.
* **CPCV:** Combinatorial Purged Cross-Validation; cross-validation method preventing serial correlation leakage.
* **Deflated Sharpe Ratio (DSR):** A probability score in `[0.0, 1.0]` testing whether an observed Sharpe ratio is statistically significant after deflating for multiple testing and non-normal returns.
* **Director:** The autonomous state machine coordinating long-range research roadmaps.
* **Evidence:** An immutable, fingerprinted record documenting an empirical finding.
* **Expectancy:** The mathematical average profit expected per trade after subtracting transaction friction.
* **Experiment:** The complete, self-contained record of a single hypothesis execution.
* **Feature:** A stationary mathematical transformation of price data calculated without look-ahead bias.
* **Holdout:** A portion of market data kept sealed and unexamined until final model verification.
* **In-Sample (IS):** The portion of historical data used for model exploration and initial testing.
* **Maximum Drawdown:** The largest peak-to-trough decline in portfolio equity.
* **Multiple Testing:** The statistical problem where running many trials increases the chance of false discoveries.
* **Out-of-Sample (OOS):** The portion of historical data used to verify performance on unseen price action.
* **Probabilistic Sharpe Ratio (PSR):** The probability that an observed Sharpe ratio exceeds a benchmark, corrected for skewness and kurtosis.
* **Profit Factor:** Gross profits divided by gross losses.
* **Provenance:** The unbroken audit trail linking an insight back to the exact code, parameters, and dataset used.
* **Research Eligibility:** A boolean platform status verifying that a dataset is verified and safe for research.
* **Scientist:** The AI-assisted research proposal subsystem operating on grounded Evidence Bundles.
* **Signal:** The numerical target allocation generated by a strategy (`[-1.0, 1.0]`).
* **Sortino Ratio:** Annualized return divided by downside deviation.
* **Strategy:** The algorithm that converts features into portfolio target allocations.
* **Trial:** A single parameter combination evaluated within a larger sweep or campaign.
* **Validation:** The mathematical process of testing whether simulation results reject the null hypothesis.

---

## 43. If You Only Remember 10 Things

1. **ATHENA is a research laboratory, not a trading bot.** It does not place live orders or manage broker accounts.
2. **Always start with a research question.** Never run random parameter combinations hoping to find a pattern.
3. **Verify your dataset before running.** Confirm your data is `AVAILABLE`, `RESEARCH ELIGIBLE`, and has a health score $\ge 90$.
4. **Win rate alone is meaningless.** A 90% win rate can go bankrupt; a 35% win rate can build sustainable wealth. Look at expectancy and drawdown.
5. **Always include friction.** Backtests without realistic spread, slippage, and commissions are financial fiction.
6. **Every trial penalizes your DSR.** Running 500 variations makes a high Sharpe statistically unimpressive under multiple-testing adjustments.
7. **Never optimize before establishing a baseline.** Pre-register a single baseline test before exploring parameters.
8. **Keep the holdout dataset sealed.** If you test on your holdout data, you destroy its power to validate the strategy.
9. **DSR is a probability score, not a Sharpe ratio.** DSR must be $\ge 0.95$ to reject the null hypothesis.
10. **A negative result is a scientific victory.** Rejecting an unprofitable strategy saves real capital before you ever take market risk.
