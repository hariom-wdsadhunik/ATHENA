# Chapter 3: End-to-End Data Flow

## 1. Purpose

### The Data Journey
Understanding how market data flows through ATHENA—from raw CSV exports to feature tensors, signal streams, backtest trades, statistical scores, catalog records, and knowledge graph nodes—is essential for every senior engineer.

```
RAW CSV FILE (MetaTrader 5 / TradingView)
    │
    ▼ [1. Dataset Platform: Ingest & Validate]
PyArrow Parquet Table (ZSTD Compressed) + SHA-256 Checksum
    │
    ▼ [2. Feature Engineering Pipeline]
Enhanced PyArrow Table (Price + RSI + ATR + Volatility + FracDiff)
    │
    ▼ [3. Strategy SDK: Signal Generation]
Signal Tensor (Target Weights: -1.0 to +1.0)
    │
    ▼ [4. Simulation Engine: Backtest Executor]
Trades Array & Equity Curve (Drag Model & Transaction Costs)
    │
    ▼ [5. Statistical Validation: CPCV / Walk-Forward]
Validation Result (DSR, PSR, PBO, Fold Distributions)
    │
    ▼ [6. Experiment Catalog: Auto-Registration]
ExperimentRecord (Persisted in registry.json & Artifact Inspector)
    │
    ▼ [7. Knowledge Engine: Discovery & Graph Ingestion]
Finding Nodes & Contradiction Edges (Knowledge Graph)
```

---

## 2. Step-by-Step Data Flow Breakdown

### Step 1: Raw Ingestion & Fingerprinting
- **Input**: Raw CSV file (`XAUUSD_M5.csv`).
- **Engine**: `DatasetService.import_dataset()` (`src/athena/datasets/service.py`).
- **Transformations**:
  1. Header normalization (`<DATE>`, `<TIME>`, `<OPEN>`, `<HIGH>`, `<LOW>`, `<CLOSE>`, `<TICKVOL>`).
  2. Timestamp parsing into UTC `pa.timestamp("ns", tz="UTC")`.
  3. Quality checks via `DatasetValidator` (duplicates, gap counting, OHLC bounds).
  4. SHA-256 streaming hash calculation via `FingerprintEngine`.
  5. Writing ZSTD-compressed Parquet table to `datasets/parquet/{symbol}_{timeframe}_{sha256[:8]}.parquet`.
- **Output**: `DatasetMetadata` & `DatasetValidationResult`.

### Step 2: Feature Transformation
- **Input**: PyArrow Parquet Table + `FeaturePipeline` config.
- **Engine**: `FeaturePipeline.transform()` (`src/athena/features/pipeline.py`).
- **Transformations**:
  1. `RSIFeatureTransformer` $\rightarrow$ Relative Strength Index values $[0, 100]$.
  2. `ATRFeatureTransformer` $\rightarrow$ Average True Range values.
  3. `RollingVolatilityTransformer` $\rightarrow$ Rolling annualised standard deviation.
  4. `FractionalDifferentiationTransformer` $\rightarrow$ Stationarity-preserved price series ($d=0.35$).
- **Output**: Augmented PyArrow Table containing engineered feature columns.

### Step 3: Signal Evaluation
- **Input**: Augmented PyArrow Table + Strategy parameters.
- **Engine**: `StrategySDK.generate_signals()` (`src/athena/strategy/sdk.py`).
- **Transformations**:
  - Evaluates rule logic: e.g. `If RSI < 30 and Close < LowerBand => Weight = +1.0 (Long)`.
  - Enforces target weight boundaries $[-1.0, +1.0]$.
- **Output**: `SignalSeries` containing timestamps and target weights.

### Step 4: Vectorized Simulation
- **Input**: SignalSeries + PyArrow OHLCV Table + Execution Config (Capital: \$100,000, Drag: 0.1, Spread: 10).
- **Engine**: `SimulationEngine.run()` (`src/athena/simulation/engine.py`).
- **Transformations**:
  1. Computes bar-to-bar returns weighted by target position.
  2. Applies linear drag model: $\text{Slippage} = \text{Drag} \times \sigma_{\text{returns}} \times \text{PositionChange}$.
  3. Deducts spread and commission costs.
  4. Constructs equity curve and extracts trade log (`Position`, `EntryPrice`, `ExitPrice`, `PnL`).
- **Output**: `PerformanceMetrics` (Sharpe: 1.84, Drawdown: -4.2%, CAGR: 22.4%).

### Step 5: Statistical Validation
- **Input**: Strategy Signals + Dataset + Simulation Engine.
- **Engine**: `CPCVValidator` (`src/athena/validation/cpcv.py`) & `WalkForwardValidator` (`src/athena/validation/walk_forward.py`).
- **Transformations**:
  1. Generates $N$ combinatorial train/test splits with purging and embargoing.
  2. Computes Deflated Sharpe Ratio (DSR) to adjust for multiple testing.
  3. Calculates Probability of Backtest Overfitting (PBO).
- **Output**: `ValidationScore` (DSR: 0.94, PSR: 0.98, PBO: 0.04).

### Step 6: Catalog Registration
- **Input**: `ExperimentResult` (Config + Metrics + ValidationScore).
- **Engine**: `ExperimentRegistry.register()` (`src/athena/catalog/registry.py`).
- **Transformations**:
  - Assigns unique ID (`EXP_000142`), computes SHA-256 result checksum, updates Pareto frontier, and persists to `artifacts/catalog/registry.json`.
- **Output**: Immutable `ExperimentRecord`.

### Step 7: Knowledge Graph Ingestion
- **Input**: `ExperimentRecord` catalog.
- **Engine**: `KnowledgeEngine.build()` (`src/athena/knowledge/engine.py`).
- **Transformations**:
  - Extracts Alpha findings, calculates Bayesian evidence factors, detects contradicting experiments, and constructs network graph nodes and edges.
- **Output**: `ResearchKnowledgeGraph`.

---

## 3. Sequence Diagram: Data Pipeline Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant CSV as Raw CSV File
    participant DS as DatasetService
    participant Feat as FeaturePipeline
    participant Strat as StrategySDK
    participant Sim as SimulationEngine
    participant Val as ValidationEngine
    participant Cat as ExperimentRegistry
    participant Know as KnowledgeEngine

    CSV->>DS: import_dataset(CSV)
    DS-->>DS: Validate OHLC & Hash SHA-256
    DS-->>Feat: Parquet Table
    Feat->>Feat: Compute RSI, ATR, FracDiff
    Feat-->>Strat: Augmented Table
    Strat->>Strat: Evaluate Signal Rules
    Strat-->>Sim: Target Weight Tensor
    Sim->>Sim: Apply Slippage & Costs
    Sim-->>Val: Performance Metrics & Trade Log
    Val->>Val: Compute CPCV, DSR, PBO
    Val-->>Cat: ExperimentResult
    Cat->>Cat: Register & Rank Pareto
    Cat-->>Know: ExperimentRecord
    Know->>Know: Ingest Findings & Update Graph
```

---

## 4. Knowledge Check (10 Questions)

1. What are the 7 stages of data flow in ATHENA?
2. Which engine converts raw CSV files to Parquet tables?
3. How is linear drag slippage calculated during simulation?
4. What output is produced by the `StrategySDK`?
5. Why are features computed before signal evaluation?
6. What is the role of CPCV in stage 5 of data flow?
7. Where are experiment records persisted after execution?
8. How does the Knowledge Engine ingest experiment records?
9. What happens if a dataset fails OHLC validation during stage 1?
10. Which cryptographic algorithm verifies data integrity across all stages?

---

## 5. Practical Exercises

### Exercise 3.1: Trace a Real CSV File
Run `python scratch/benchmark_v3_datasets.py` to trace the data flow from CSV import through Parquet conversion and validation scoring.
