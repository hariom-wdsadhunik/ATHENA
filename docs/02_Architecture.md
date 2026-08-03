# ATHENA v2 — High-Level System Architecture

**Document Version:** v2.0.0  
**Status:** Approved Technical Architecture  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document specifies the high-level system architecture for **ATHENA v2**. It defines the system components, module boundaries, data flow pipelines, folder structures, and architectural design principles. 

The architecture guarantees strict compliance with `01_Constitution.md`, ensuring modularity, temporal integrity, data immutability, and deterministic execution across the quantitative research lifecycle.

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [Architectural Philosophy](#3-architectural-philosophy)
4. [System Overview & Block Diagram](#4-system-overview--block-diagram)
5. [Core Modules & Responsibilities](#5-core-modules--responsibilities)
   * [5.1 Core Engine](#51-core-engine)
   * [5.2 Data Layer (Loader & Cleaner)](#52-data-layer-loader--cleaner)
   * [5.3 Feature Engine](#53-feature-engine)
   * [5.4 Strategy SDK](#54-strategy-sdk)
   * [5.5 Simulation Engine](#55-simulation-engine)
   * [5.6 Validation & Statistical Engine](#56-validation--statistical-engine)
   * [5.7 Reporting & Storage Layer](#57-reporting--storage-layer)
   * [5.8 Configuration Engine](#58-configuration-engine)
6. [Data Flow Architecture](#6-data-flow-architecture)
7. [Repository Folder Structure](#7-repository-folder-structure)
8. [Cross References](#8-cross-references)
9. [Revision History](#9-revision-history)
10. [Future Improvements](#10-future-improvements)

---

## 3. Architectural Philosophy

ATHENA v2 is built on five architectural pillars:
1. **Layered Decoupling**: Modules communicate strictly through strongly typed Data Contracts ([05_Technical_Requirements.md](05_Technical_Requirements.md)). Lower-level engines have zero awareness of higher-level research workflows.
2. **Vector-First Execution with Event-Driven Rigor**: Feature computation and baseline metrics utilize vectorized linear algebra for performance, while backtest simulation enforces tick/bar step-by-step temporal isolation to eliminate look-ahead leakage.
3. **Immutable State Transitions**: State within the simulation loop is updated via explicit immutable transitions, preventing accidental side-effects.
4. **Configuration-Driven Reproducibility**: Every research run is fully defined by a declarative, versioned YAML configuration schema.
5. **Pluggable Storage Abstraction**: Data persistence layers interact via standardized repository interfaces, supporting Parquet, Arrow, and relational data backends seamlessly.

---

## 4. System Overview & Block Diagram

The following diagram illustrates the high-level component topology and data flow direction in ATHENA v2:

```text
+-----------------------------------------------------------------------------------+
|                               ATHENA v2 CORE ENGINE                               |
|                                                                                   |
|  +---------------------+        +--------------------+        +----------------+  |
|  |     DATA LAYER      |        |   FEATURE ENGINE   |        |  STRATEGY SDK  |  |
|  | (Loader / Cleaner)  |------->| (Extract / Transform)------>| (Alpha Models) |  |
|  +---------------------+        +--------------------+        +----------------+  |
|            |                             |                            |           |
|            v                             v                            v           |
|  +-----------------------------------------------------------------------------+  |
|  |                             SIMULATION ENGINE                               |  |
|  |               (Event Loop, Order Match, Portfolio Tracking)                 |  |
|  +-----------------------------------------------------------------------------+  |
|                                          |                                        |
|                                          v                                        |
|  +-----------------------------------------------------------------------------+  |
|  |                     VALIDATION & STATISTICAL ENGINE                         |  |
|  |              (DSR, PSR, Permutation Tests, Overfitting Checks)              |  |
|  +-----------------------------------------------------------------------------+  |
|                                          |                                        |
|                                          v                                        |
|  +-----------------------------------------------------------------------------+  |
|  |                             REPORTING & STORAGE                             |  |
|  |                 (Parquet Storage, Tearsheets, Audit Logs)                   |  |
|  +-----------------------------------------------------------------------------+  |
+-----------------------------------------------------------------------------------+
```

---

## 5. Core Modules & Responsibilities

### 5.1 Core Engine
* **Responsibility**: Orchestrates research pipeline execution, manages system lifecycle, enforces global configurations, and handles error propagation.
* **Key Contracts**: `EngineContext`, `PipelineRunner`.

### 5.2 Data Layer (Loader & Cleaner)
* **Responsibility**: Ingests raw market time-series (OHLCV, tick, order book depth), performs cleaning, missing value interpolation, corporate action adjustments, and stores immutable versioned datasets.
* **Key Contracts**: `DataLoader`, `DataCleaner`, `DatasetSchema`.

### 5.3 Feature Engine
* **Responsibility**: Computes mathematical indicators, time-series transformations, volatility measures, and ML features. Enforces zero look-ahead bias through temporal alignment wrappers.
* **Key Contracts**: `FeatureTransformer`, `FeaturePipeline`, `FeatureMatrix`.

### 5.4 Strategy SDK
* **Responsibility**: Provides abstract base classes and interfaces for formulating quantitative signals, alpha hypotheses, and portfolio weighting logic.
* **Key Contracts**: `AbstractStrategy`, `SignalGenerator`, `PortfolioTarget`.

### 5.5 Simulation Engine
* **Responsibility**: Executes step-by-step vector/event simulation of portfolio decisions against market data. Simulates realistic execution drag (slippage models, fee structures, liquidity constraints).
* **Key Contracts**: `Simulator`, `ExecutionModel`, `PortfolioState`.

### 5.6 Validation & Statistical Engine
* **Responsibility**: Evaluates backtest performance metrics against statistical significance thresholds. Computes Deflated Sharpe Ratio (DSR), Probabilistic Sharpe Ratio (PSR), Walk-Forward Validation (Rolling, Anchored, Expanding windows), Combinatorial Purged Cross-Validation (CPCV with Purging & Embargoing), and Monte Carlo Resampling (Trade Order Shuffle, Bootstrap, Stationary Bootstrap).
* **Key Contracts**: `AbstractValidator`, `StatisticalValidator`, `WalkForwardValidator`, `CPCVValidator`, `MonteCarloValidator`, `VALIDATOR_REGISTRY`, `create_validator`.

### 5.7 Reporting & Storage Layer
* **Responsibility**: Persists experimental artifacts, exports structural data to Parquet/Arrow, generates institutional quantitative research reports (Markdown, HTML Tearsheet, JSON), and produces standalone SVG vector charts.
* **Key Contracts**: `StorageRepository`, `ResearchReportEngine`, `EnhancedReportBuilder`, `SVGVisualizer`, `MarkdownReportRenderer`, `HTMLReportRenderer`, `JSONReportRenderer`.

### 5.8 Hyperparameter Optimization Engine
* **Responsibility**: Provides production-grade hyperparameter optimization supporting Grid Search, Random Search, Bayesian Optimization (stub for ENG-16), early stopping, parallel execution, deterministic random seeds, and polymorphic integration into `ExperimentOrchestrator`.
* **Key Contracts**: `AbstractOptimizer`, `GridSearchOptimizer`, `RandomSearchOptimizer`, `BayesianOptimizer`, `OptimizationTrial`, `OptimizationResult`, `OPTIMIZER_REGISTRY`, `create_optimizer`.

### 5.9 Experiment Orchestration & CLI Engine
* **Responsibility**: Coordinates complete research lifecycle execution (Dataset -> Hyperparameter Optimization -> Features -> Strategy -> Simulation -> Out-of-Sample Validation -> Reporting & Storage), enforces immutability, handles error propagation, and exposes CLI commands (`athena run`, `athena validate-config`, `athena version`).
* **Key Contracts**: `ExperimentOrchestrator`, `CLI`.

---

## 6. Data Flow Architecture

```text
[ Raw Data Source ]
        |
        v (Ingestion & Schema Validation)
[ Data Loader ]
        |
        v (Imputation, Cleaning & Outlier Removal)
[ Data Cleaner ] ---> [ Immutable Parquet Lake ]
        |
        v (Hyperparameter Optimization Loop - Grid / Random / Bayesian)
[ Optimization Engine ]
        |
        v (Rolling Window Transformations - Strict t <= T)
[ Feature Engine ]
        |
        v (Alpha Signal Generation)
[ Strategy SDK ]
        |
        v (Temporal Step-by-Step Backtest & Drag Modeling)
[ Simulation Engine ]
        |
        v (Out-of-Sample Validation: Statistical / Walk Forward / CPCV / Monte Carlo)
[ Validation Engine ]
        |
        v (Research Report Enhancement Engine: SVG Charts, Tearsheets, Parquet Storage)
[ Reporting & Storage ]
```

---

## 7. Repository Folder Structure & Inter-Package Dependency Rules

### 7.1 Repository Layout
```text
athena/
├── docs/                        # Complete Documentation Suite (00 to 09)
│   ├── diagrams/                # Architectural Visuals
│   ├── examples/                # Configuration Schemas & References
│   └── decisions/               # Architecture Decision Records (ADRs)
├── src/                         # Core Source Package
│   ├── athena/
│   │   ├── core/                # Infrastructure, Exceptions, Types & Extensions
│   │   ├── models/              # Canonical Domain Models
│   │   ├── config/              # Pydantic Configuration Schemas
│   │   ├── data/                # Data Ingestion, Cleaning & Data Schemas
│   │   ├── features/            # Vectorized Feature Pipeline & Transformers
│   │   ├── strategy/            # Strategy SDK & Signal Generators
│   │   ├── simulation/          # Vector/Event Backtest Simulator & Drag Models
│   │   ├── validation/          # Statistical Engine (DSR, PSR, CPCV, Walk-Forward, Monte Carlo)
│   │   ├── optimization/        # Hyperparameter Optimization Engine (Grid, Random, Bayesian)
│   │   ├── reporting/           # Research Report Enhancement Engine (SVG, HTML, MD, JSON)
│   │   ├── orchestrator.py      # Master Experiment Orchestrator
│   │   ├── storage/             # Parquet Persistence & SHA-256 Integrity
│   │   └── cli/                 # Unified Command Line Interface
├── tests/                       # Complete Test Suite
│   ├── unit/                    # Micro-level Contract & Unit Tests
│   ├── property/                # Hypothesis Property-based Invariant Tests
│   └── integration/             # End-to-End Pipeline Data Flow Tests
├── benchmarks/                  # Performance & Memory SLA Benchmarks
├── configs/                     # Production Research YAML Configurations
└── README.md                    # Root Repository Overview
```

### 7.2 Inter-Package Layer Hierarchy & Dependency Matrix

As established in [ADR-0002](decisions/ADR-0002-package-structure-and-layered-architecture.md), subpackage dependencies flow strictly top-to-bottom across 9 explicit layers:

| Layer Level | Subpackage | Allowed Imports | Responsibilities |
| :--- | :--- | :--- | :--- |
| **Level 0** | `athena.core` (`exceptions`, `types`, `constants`, `interfaces`, `registry`, `result`, `logging`, `events`, `metadata`) | *None* | Root exception hierarchy (`AthenaError`), types, interfaces, registry, Result monad, logging, events, & metadata. |
| **Level 0.5**| `athena.models` | `Level 0` | Canonical immutable domain models (`Candle`, `Dataset`, `Feature`, `Signal`, `Trade`, `Position`, `Order`, `Experiment`, `Hypothesis`, `ValidationResult`, `Metric`, `Report`). |
| **Level 1** | `athena.config` | `Level 0, Level 0.5` | Pydantic schema validation (`ExperimentConfig`). |
| **Level 2** | `athena.data` | `Level 0..1` | Loaders (`DataLoader`) and cleaners (`DataCleaner`). |
| **Level 3** | `athena.features` | `Level 0..2` | Feature pipeline (`FeaturePipeline`) & mathematical transforms. |
| **Level 4** | `athena.strategy` | `Level 0..3` | Strategy abstractions (`AbstractStrategy`) & signals. |
| **Level 5** | `athena.simulation` | `Level 0..4` | Backtest engine (`Simulator`) & market drag models. |
| **Level 6** | `athena.validation` | `Level 0..5` | Statistical metrics & OOS validators (`StatisticalValidator`, `WalkForwardValidator`, `CPCVValidator`, `MonteCarloValidator`). |
| **Level 7** | `athena.orchestrator`, `athena.reporting`, `athena.storage` | `Level 0..6` | Master orchestrator (`ExperimentOrchestrator`), reporting engine (`ResearchReportEngine`), & Parquet storage (`StorageRepository`). |
| **Level 8** | `athena.cli` | `Level 0..7` | Unified CLI commands (`athena run`, `athena validate-config`, `athena version`). |

### 7.3 Formal Proof of Acyclic Dependencies (Zero Circular Imports)

Let $G = (V, E)$ be the directed import graph where $V = \{L_0, L_1, \dots, L_8\}$ and $(L_i, L_j) \in E$ denotes an import statement from layer $L_i$ to layer $L_j$.

**Rule**: An import $(L_i, L_j)$ is valid if and only if $i > j$.

**Proof**:
1. Assume there exists a directed cycle $C = (v_1, v_2, \dots, v_k, v_1)$ in $G$.
2. By definition, for every edge $(v_m, v_{m+1})$, $level(v_m) > level(v_{m+1})$.
3. Transitively along cycle $C$: $level(v_1) > level(v_2) > \dots > level(v_k) > level(v_1)$, which implies $level(v_1) > level(v_1)$.
4. Contradiction. Therefore, graph $G$ is strictly acyclic (DAG). Circular dependencies are mathematically impossible under this architecture. $\blacksquare$

---

## 8. Cross References

* [01_Constitution.md](01_Constitution.md) — System principles governing modularity and data immutability.
* [03_Developer_Guide.md](03_Developer_Guide.md) — Coding standards for implementing modules.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Detailed functional specs and contract signatures.
* [07_API_Reference.md](07_API_Reference.md) — Public API specifications for all modules.
* [09_QA_Handbook.md](09_QA_Handbook.md) — Verification protocols for component architecture.
* [decisions/ADR-0002-package-structure-and-layered-architecture.md](decisions/ADR-0002-package-structure-and-layered-architecture.md) — Architectural decision record on layered architecture.


---

## 9. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial architectural specification release for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization for WalkForward, CPCV, MonteCarlo, Orchestrator, & Reporting Engine. |

---

## 10. Future Improvements

1. Define distributed execution layer architecture (e.g., Ray / Dask cluster integration) for high-dimensional feature searches.
2. Formulate streaming real-time research replay interface specification without altering offline simulation contracts.
