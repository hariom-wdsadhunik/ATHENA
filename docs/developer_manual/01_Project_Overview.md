# Chapter 1: Project Overview

## 1. Purpose

### Why ATHENA Exists
ATHENA (Automated Trading & Hypothesis Evaluation Quantitative Framework) was created to solve a fundamental crisis in systematic quantitative finance: **reproducibility failure, overfitting, and lookahead bias**. 

In conventional trading system development, researchers manually craft trading rules, tweak parameters on historical data until backtest curves look appealing, and deploy strategies into live markets. This naive workflow almost universally fails due to:
1. **Selection Bias under Multiple Testing**: Testing hundreds of rule variants on the same historical dataset guarantees finding high Sharpe ratio strategies purely by chance.
2. **Lookahead Bias & Data Leakage**: Inadvertently using future information (e.g. global normalization, unpurged cross-validation) during signal generation or feature transformation.
3. **Data Quality Degradation**: Ingesting unvalidated, duplicate, or OHLC-logically corrupted market data without deterministic validation.
4. **Lack of Cryptographic Reproducibility**: Inability to re-create exact quantitative experiment results months later due to mutable configurations or random seeds.

### The Problem ATHENA Solves
ATHENA transforms quantitative research from subjective intuition into a **rigorous, deterministic, self-correcting scientific process**. It establishes:
- **Zero Hidden State**: Every computation is an immutable transformation of explicit input configurations.
- **Zero Live Trading Invariant**: ATHENA operates purely as a quantitative research, backtesting, and validation framework. It enforces a strict separation between research evaluation and execution, requiring explicit human sign-off gates for any production promotion.
- **Cryptographic Auditability**: Every dataset, experiment configuration, feature pipeline, and report is hash-verified via SHA-256 digests.
- **Statistically Sound Validation**: Implements Combinatorial Purged Cross-Validation (CPCV), Walk-Forward Analysis, Deflated Sharpe Ratio (DSR), Probabilistic Sharpe Ratio (PSR), and Probability of Overfitting (PBO) to rigorously filter statistical noise from true market alpha.

### Where it Fits in the Architecture
ATHENA serves as the **core quantitative intelligence kernel** of the research platform. It interfaces with raw market CSV files from MetaTrader 5 / TradingView, cleans and stores them as ZSTD-compressed Parquet files, executes vectorized backtests, extracts knowledge findings, and exposes an interactive browser workspace via FastAPI.

```
+-----------------------------------------------------------------------+
|                     ATHENA RESEARCH PLATFORM                          |
|                                                                       |
|  +--------------------+   +---------------------+   +--------------+  |
|  |  Dataset Platform  |   |  Quantitative Engine|   |  AI Research |  |
|  | (Parquet/Validator)|-->| (CPCV/WF/Simulator) |-->|   Scientist  |  |
|  +--------------------+   +---------------------+   +--------------+  |
|                                                              |        |
|                                                              v        |
|  +--------------------+   +---------------------+   +--------------+  |
|  | Interactive SPA UI |<--|  FastAPI REST / WS  |<--| Autonomous   |  |
|  | (Vanilla ES Module)|   |  Workspace Server   |   |   Director   |  |
|  +--------------------+   +---------------------+   +--------------+  |
+-----------------------------------------------------------------------+
```

---

## 2. Architecture & Design Principles

### Core Principles
1. **Immutability First**: Domain models (Candles, Datasets, Signals, Configs) are implemented using frozen Pydantic models or dataclasses. Once created, state cannot be mutated.
2. **Vectorized Computation**: All price transformation, indicator calculation, and signal evaluation operations use PyArrow, NumPy, and Polars to achieve zero-copy throughput exceeding $35,000$ rows/second.
3. **Pure Functional Pipelines**: Transformations map $f(\text{Data}, \text{Config}) \rightarrow \text{Result}$ with zero side effects.
4. **Explicit Configuration over Convention**: Every hyperparameter, timeframe, slippage model, and seed is explicitly codified in YAML/Pydantic schemas.

---

## 3. Folder Structure

```
src/athena/
├── __init__.py           # Package version and export definitions
├── cli.py                # Command Line Interface (Typer-based entry point)
├── orchestrator.py       # Master ExperimentOrchestrator pipeline coordinator
├── runner.py             # PipelineRunner script executor
├── core/                 # Foundation: types, exceptions, logging, event bus, result types
├── config/               # Pydantic schemas, YAML parsers, search spaces
├── datasets/             # v3 Dataset Management Platform (ingestion, Parquet, registry)
├── data/                 # Legacy MT5/TradingView adapters and validation
├── features/             # FeatureTransformer base, RSI/ATR/Vol/FracDiff implementations
├── strategy/             # Strategy SDK, Signal models, mean-reversion & trend strategies
├── simulation/           # Vectorized backtest simulator, linear drag, transaction cost models
├── validation/           # CPCV, Walk-Forward, Monte Carlo, DSR/PSR/PBO statistical validators
├── reporting/            # TearSheets, SVG visualizers, Markdown generator, snapshot registry
├── catalog/              # Persistent experiment registry, search, Pareto ranking, exporter
├── intelligence/         # Feature importance, SHAP adapters, sensitivity, regime detectors
├── knowledge/            # Finding extractor, Bayesian evidence ledger, contradiction graph
├── scientist/            # EVOI research planner, reasoning engine, proposal recommender
├── director/             # 7-State FSM, system monitor, compute budgeter, human gate
├── campaign/             # Multi-hypothesis DAG runner, evidence accumulator
└── workspace/            # FastAPI server, REST routers, WebSocket manager, static SPA UI
```

---

## 4. Code Walkthrough

### Key Core Exceptions (`src/athena/core/exceptions.py`)
```python
class AthenaError(Exception):
    """Base exception for all ATHENA framework errors."""

class DatasetError(AthenaError):
    """Raised when dataset validation or loading fails."""

class FeatureError(AthenaError):
    """Raised when feature transformation fails or data leakage is detected."""

class StrategyExecutionError(AthenaError):
    """Raised when strategy signal generation fails or weights violate bounds."""
```

### Main Pipeline Orchestration Entry Point (`src/athena/orchestrator.py`)
```python
class ExperimentOrchestrator:
    """Executes a single quantitative research experiment pipeline deterministically."""
    
    def run_experiment(self, config: ExperimentConfig) -> ExperimentResult:
        # 1. Load Parquet Dataset
        # 2. Compute Features
        # 3. Generate Signals
        # 4. Run Vectorized Backtest Simulation
        # 5. Execute Walk-Forward & CPCV Validation
        # 6. Compute Statistical Metrics (DSR, PSR, PBO)
        # 7. Generate Reports & Auto-Register in Catalog
```

---

## 5. Execution Flow

```
[ User / CLI / Director ]
          │
          ▼
   ExperimentConfig (YAML / Pydantic)
          │
          ▼
   ExperimentOrchestrator.run_experiment()
          │
   ┌──────┴───────────────────────────────────────────────────────┐
   │ 1. Load Dataset       -> src/athena/datasets/service.py      │
   │ 2. Compute Features   -> src/athena/features/pipeline.py     │
   │ 3. Generate Signals   -> src/athena/strategy/sdk.py          │
   │ 4. Run Simulation     -> src/athena/simulation/engine.py     │
   │ 5. Validate (CPCV/WF) -> src/athena/validation/cpcv.py       │
   │ 6. Rank & Register    -> src/athena/catalog/registry.py     │
   │ 7. Extract Knowledge  -> src/athena/knowledge/engine.py     │
   └──────┬───────────────────────────────────────────────────────┘
          ▼
   ExperimentResult (Saved in Catalog & Displayed in Workspace UI)
```

---

## 6. Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as Senior Engineer / UI
    participant CLI as CLI / REST API
    participant Orch as ExperimentOrchestrator
    participant DS as DatasetService
    participant Feat as FeaturePipeline
    participant Sim as Simulator
    participant Val as CPCV / WalkForward
    participant Cat as ExperimentRegistry

    User->>CLI: athena run --config exp_001.yaml
    CLI->>Orch: run_experiment(config)
    Orch->>DS: get_dataset("DS_000001")
    DS-->>Orch: PyArrow Table (Parquet)
    Orch->>Feat: transform(table)
    Feat-->>Orch: Table + Features (RSI, ATR, Vol)
    Orch->>Sim: simulate(signals, capital=100k)
    Sim-->>Orch: PerformanceMetrics (Sharpe, Drawdown, Trades)
    Orch->>Val: evaluate(table, strategy)
    Val-->>Orch: ValidationScore (DSR, PSR, PBO)
    Orch->>Cat: register(experiment_result)
    Cat-->>Orch: SHA-256 Digest
    Orch-->>CLI: ExperimentResult (Status: PASSED)
    CLI-->>User: Display Summary Report
```

---

## 7. Dependency Diagram

```mermaid
flowchart TD
    CLI[src/athena/cli.py] --> Orch[src/athena/orchestrator.py]
    API[src/athena/workspace/server/routes] --> Orch
    Orch --> DS[src/athena/datasets/service.py]
    Orch --> Feat[src/athena/features/pipeline.py]
    Orch --> Strat[src/athena/strategy/sdk.py]
    Orch --> Sim[src/athena/simulation/engine.py]
    Orch --> Val[src/athena/validation/cpcv.py]
    Orch --> Cat[src/athena/catalog/registry.py]
    Orch --> Know[src/athena/knowledge/engine.py]
```

---

## 8. Real Execution Example

Executing a baseline experiment via CLI:
```bash
python -m athena.cli run --config configs/experiments/xauusd_mean_reversion.yaml
```

Output:
```
=====================================================================================
  ATHENA Quantitative Research Pipeline Execution
=====================================================================================
[OK] Dataset Loaded: 'DS_000001' (XAUUSD M5, 698,442 rows)
[OK] Features Computed: RSI(14), ATR(14), Volatility(20), FracDiff(d=0.35)
[OK] Signals Generated: MeanReversionStrategy (Long: 142, Short: 138)
[OK] Simulation Completed: Sharpe: 1.84, Max DD: -4.2%, Profit Factor: 1.62
[OK] CPCV Validation: DSR: 0.94, PSR: 0.98, PBO: 0.04 (PASSED)
[OK] Catalog Registration: Exp ID: EXP_000142 | Checksum: 8f3a11b0...
```

---

## 9. How to Debug
1. **Verify Environment**: Run `python -m ruff check src tests scratch` and `python -m mypy --strict src`.
2. **Inspect Exception Context**: Catch `AthenaError` and inspect `err.context_dict`.
3. **Inspect Output Directories**: Check `artifacts/` and `datasets/registry/registry.json`.

---

## 10. How to Extend Safely
- Always inherit from established base classes (`FeatureTransformer`, `BaseStrategy`, `BaseValidator`).
- Ensure all models are immutable using Pydantic `model_config = ConfigDict(frozen=True)`.
- Never modify raw CSV files in `datasets/raw/`.

---

## 11. Best Practices
- **Strict Typing**: Maintain 100% MyPy `--strict` compliance across all `src/` modules.
- **Deterministic Seeds**: Pass `seed: int = 42` to all Monte Carlo and optimization routines.
- **No Global Mutables**: Never use module-level mutable lists or dictionaries.

---

## 12. Warnings
- ⚠️ **Never perform feature transformations on combined train+test sets**; fit parameters strictly on training windows to avoid data leakage.
- ⚠️ **Never bypass human approval gates** when executing campaigns.

---

## 13. FAQ

#### Q1: Can ATHENA trade live in production?
**A**: No. ATHENA enforces a strict **Zero Live Trading Invariant**. It is exclusively a research, backtesting, and quantitative validation framework.

#### Q2: What data formats does ATHENA support?
**A**: ATHENA ingests MetaTrader 5 and TradingView CSV exports, validates quality, and stores them as ZSTD-compressed Parquet files.

#### Q3: How is lookahead bias prevented?
**A**: Through Combinatorial Purged Cross-Validation (CPCV) with temporal isolation, embargoing overlapping bars, and strictly fitting feature transformations on isolated training windows.

#### Q4: Where are experiment results stored?
**A**: In `artifacts/catalog/registry.json` with associated Parquet backtest tables and JSON metadata.

#### Q5: Is FastAPI required to run backtests?
**A**: No. Backtests can be executed directly via Python API (`ExperimentOrchestrator`) or CLI (`python -m athena.cli`).

---

## 14. Knowledge Check (10 Questions)

1. What primary quantitative research problems does ATHENA solve?
2. What is the **Zero Live Trading Invariant**?
3. Which storage file format is the exclusive input gateway for ATHENA research workflows?
4. What Pydantic configuration flag enforces model immutability?
5. How does ATHENA guarantee cryptographic reproducibility of experiment runs?
6. Which module orchestrates the 7-stage end-to-end experiment pipeline?
7. What is the role of CPCV in validation?
8. Name four key metrics computed by statistical validation in ATHENA.
9. How are raw source CSV files treated during dataset ingestion?
10. Where is the catalog registry JSON file stored on disk?

---

## 15. Practical Exercises

### Exercise 1.1: Verify Framework Setup
Run `python -m pytest` and `python -m mypy --strict src` to confirm all 289 unit tests pass and typing is clean.

### Exercise 1.2: Trace Orchestrator Flow
Open [`src/athena/orchestrator.py`](file:///D:/Athena/src/athena/orchestrator.py) and follow `run_experiment()` from dataset loading through statistical validation.
