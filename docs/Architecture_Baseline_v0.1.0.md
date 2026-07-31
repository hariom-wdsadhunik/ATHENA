# ATHENA v2 — Architecture Baseline v0.1.0

**Document Version**: 1.0.0  
**Release Tag**: `v0.1.0` (Foundation Release)  
**Status**: Frozen Baseline Architecture  
**Repository**: `D:\Athena`  

---

## 1. Overview & System Purpose

ATHENA v2 is a **Quantitative Research Laboratory** engineered for deterministic financial time-series feature calculation, zero-leakage temporal auditing, statistical hypothesis validation (PSR/DSR), execution drag simulation, and research artifact generation. It is **NOT** a live trading bot, execution gateway, or automated order-routing Expert Advisor (EA).

This document freezes the initial v0.1.0 baseline architecture prior to Phase 2 hardening and refactoring.

---

## 2. Complete Package Tree (`D:\Athena`)

```text
D:\Athena\
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.yml
│   │   └── feature_request.yml
│   ├── workflows/
│   │   └── ci.yml
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/
│   ├── decisions/
│   │   ├── ADR-0001-core-technology-stack-and-type-system.md
│   │   ├── ADR-0002-package-structure-and-layered-architecture.md
│   │   ├── ADR-0003-data-contracts-and-temporal-isolation.md
│   │   ├── ADR-0004-error-handling-and-exception-hierarchy.md
│   │   └── README.md
│   ├── diagrams/
│   ├── examples/
│   ├── 00_README.md
│   ├── 01_Constitution.md
│   ├── 02_Architecture.md
│   ├── 03_Developer_Guide.md
│   ├── 04_Research_Methodology.md
│   ├── 05_Technical_Requirements.md
│   ├── 06_Implementation_Roadmap.md
│   ├── 07_API_Reference.md
│   ├── 08_Experiment_Catalog.md
│   ├── 09_QA_Handbook.md
│   ├── Architecture_Baseline_v0.1.0.md
│   └── DECISION_LOG.md
├── src/
│   └── athena/
│       ├── config/
│       │   ├── __init__.py
│       │   └── schema.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── constants.py
│       │   ├── events.py
│       │   ├── exceptions.py
│       │   ├── interfaces.py
│       │   ├── logging.py
│       │   ├── metadata.py
│       │   ├── registry.py
│       │   ├── result.py
│       │   ├── runner.py
│       │   └── types.py
│       ├── data/
│       │   ├── __init__.py
│       │   ├── cleaner.py
│       │   ├── loader.py
│       │   └── schemas.py
│       ├── features/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   ├── pipeline.py
│       │   └── transformers.py
│       ├── models/
│       │   ├── __init__.py
│       │   ├── market.py
│       │   └── research.py
│       ├── reporting/
│       │   ├── __init__.py
│       │   └── tearsheet.py
│       ├── simulation/
│       │   ├── __init__.py
│       │   ├── drag.py
│       │   ├── engine.py
│       │   └── result.py
│       ├── storage/
│       │   ├── __init__.py
│       │   └── repository.py
│       ├── strategy/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   └── signals.py
│       ├── validation/
│       │   ├── __init__.py
│       │   ├── cross_val.py
│       │   └── statistical.py
│       ├── __init__.py
│       └── cli.py
├── tests/
│   ├── statistical/
│   │   ├── __init__.py
│   │   └── test_zero_leakage.py
│   └── unit/
│       ├── __init__.py
│       ├── test_config.py
│       ├── test_core_extensions.py
│       ├── test_core_infrastructure.py
│       ├── test_data.py
│       ├── test_domain_models.py
│       ├── test_features.py
│       ├── test_runner_cli.py
│       ├── test_simulation.py
│       ├── test_storage_reporting.py
│       ├── test_strategy.py
│       └── test_validation.py
├── .gitignore
├── CHANGELOG.md
├── CITATION.cff
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
├── README.md
├── ROADMAP.md
├── SECURITY.md
└── TECHNICAL_DEBT.md
```

---

## 3. Layered Dependency Graph & Hierarchy

ATHENA v2 implements a strict 9-Level Layered Architecture where imports must flow strictly from higher levels down to lower levels ($L_i > L_j$):

```text
Level 8: [ athena.cli / athena.core.runner ]
   │
   ▼
Level 7: [ athena.reporting / athena.storage ]
   │
   ▼
Level 6: [ athena.validation ]
   │
   ▼
Level 5: [ athena.simulation ]
   │
   ▼
Level 4: [ athena.strategy ]
   │
   ▼
Level 3: [ athena.features ]
   │
   ▼
Level 2: [ athena.data ]
   │
   ▼
Level 1: [ athena.config ]
   │
   ▼
Level 0.5: [ athena.models ]
   │
   ▼
Level 0: [ athena.core (exceptions, types, constants, interfaces, registry, result, logging, events, metadata) ]
```

### Dependency Rules

1. **Self-Containment**: `Level 0` (`athena.core`) must have zero dependencies on any higher layer (`Level 0.5` through `Level 8`).
2. **Immutable Domain Layer**: `Level 0.5` (`athena.models`) depends strictly on `Level 0`.
3. **Acyclic Import Graph**: A module at Level $K$ can only import modules at Level $M$ where $M < K$.

---

## 4. Module Responsibilities Matrix

| Layer | Package Path | Primary Classes / Modules | Core Responsibilities |
|---|---|---|---|
| **Level 0** | `athena.core` | `AthenaError`, `Registry`, `Result`, `configure_logging`, `EventBus`, `ExecutionMetadata`, `compute_sha256_dict` | Exception hierarchy, generic component registry, monadic Result, structured logging, in-memory event bus, SHA-256 lineage metadata. |
| **Level 0.5** | `athena.models` | `Candle`, `Dataset`, `Order`, `Trade`, `Position`, `Feature`, `Signal`, `Hypothesis`, `Experiment`, `Metric`, `ValidationResult`, `Report` | Canonical immutable Pydantic v2 domain models with validation rules, immutability (`frozen=True`), and dictionary serialization. |
| **Level 1** | `athena.config` | `ExperimentConfig`, `DatasetConfig`, `FeatureConfig`, `StrategyConfig`, `SimulationConfig`, `ValidationConfig` | Pydantic schema validation & YAML parsing/serialization for experiment configuration files. |
| **Level 2** | `athena.data` | `DataLoader`, `DataCleaner`, `OHLCV_PYARROW_SCHEMA` | Parquet/CSV file loading, symbol filtering, date slicing, monotonic timestamp checks, and price anomaly sanitization. |
| **Level 3** | `athena.features` | `FeatureMatrix`, `AbstractFeatureTransformer`, `FractionalDiffTransformer`, `RollingZScoreTransformer`, `RSIFeatureTransformer`, `ATRFeatureTransformer`, `FeaturePipeline` | Feature computation and automated zero look-ahead data leakage temporal auditing. |
| **Level 4** | `athena.strategy` | `SignalDataFrame`, `AbstractStrategy`, `MeanReversionStrategy`, `TrendFollowingStrategy` | Strategy signal generation with strict position weight bound $[-1.0, 1.0]$ enforcement. |
| **Level 5** | `athena.simulation` | `AbstractDragModel`, `LinearSlippageModel`, `SquareRootSlippageModel`, `Simulator`, `SimulationResult` | Vectorized & event-driven backtest simulation engine with transaction fee and slippage drag subtraction. |
| **Level 6** | `athena.validation` | `calculate_psr`, `calculate_dsr`, `StatisticalValidator`, `CombinatorialPurgedCV` | Probabilistic Sharpe Ratio (PSR), Deflated Sharpe Ratio (DSR), hypothesis validation gates, and CPCV cross-validation with purging & embargoing. |
| **Level 7** | `athena.storage`, `athena.reporting` | `StorageRepository`, `ReportGenerator` | SHA-256 integrity-verified artifact persistence (Parquet/JSON/YAML) and HTML/Markdown tearsheet generation. |
| **Level 8** | `athena.core.runner`, `athena.cli` | `PipelineRunner`, Typer CLI (`athena run`, `athena validate-config`, `athena version`) | End-to-end experiment pipeline orchestrator and CLI application interface. |

---

## 5. Public API Map

### Base Abstractions & Interfaces
- `athena.core.interfaces.ComponentInterface` — Named plugin component interface (`name: str`).
- `athena.core.interfaces.SerializableInterface` — State serialization interface (`to_dict() -> dict[str, Any]`).
- `athena.core.registry.Registry[T]` — Thread-safe component factory registry (`register`, `get`, `list_all`).
- `athena.core.result.Result[T, E]` — Monadic `Ok[T]` / `Err[E]` container.
- `athena.core.events.EventBus` — Synchronous in-memory event dispatching (`subscribe`, `publish`).

### Domain & Configuration
- `athena.models.market.*` — Immutable market domain models (`Candle`, `Dataset`, `Order`, `Trade`, `Position`).
- `athena.models.research.*` — Immutable research domain models (`Feature`, `Signal`, `Hypothesis`, `Experiment`, `Metric`, `ValidationResult`, `Report`).
- `athena.config.schema.ExperimentConfig` — Top-level experiment YAML schema container (`from_yaml`, `to_yaml`).

### Feature & Strategy SDK
- `athena.features.base.AbstractFeatureTransformer` — Abstract base transformer class (`name`, `category`, `lookback_window`, `transform(table: pa.Table)`).
- `athena.features.pipeline.FeaturePipeline` — Orchestrator with `transform(table, transformers)` and `_verify_zero_leakage()`.
- `athena.strategy.base.AbstractStrategy` — Abstract strategy class (`compute_weights`, `generate_signals`).
- `athena.strategy.base.SignalDataFrame` — Validated signal container wrapping PyArrow table.

### Simulation & Validation Engine
- `athena.simulation.drag.AbstractDragModel` — Base market drag model (`calculate_drag(price, quantity, side)`).
- `athena.simulation.engine.Simulator` — Backtest simulator (`run_simulation(market_data, signals, drag_model)`).
- `athena.validation.statistical.StatisticalValidator` — Hypothesis validation gate (`evaluate(sim_result, trials_count)`).
- `athena.validation.cross_val.CombinatorialPurgedCV` — CPCV split generator (`split(num_samples)`).

---

## 6. Extension Points & Plugin Architecture

ATHENA v2 provides 4 standardized extension points:

1. **Custom Feature Transformers**: Subclass `AbstractFeatureTransformer` in `athena.features.base` and implement `transform(table: pa.Table) -> pa.Array`.
2. **Custom Alpha Strategies**: Subclass `AbstractStrategy` in `athena.strategy.base` and implement `compute_weights(feature_matrix: FeatureMatrix) -> pa.Array`.
3. **Custom Execution Drag Models**: Subclass `AbstractDragModel` in `athena.simulation.drag` and implement `calculate_drag(price: float, quantity: float, side: TradeSide) -> tuple[float, float]`.
4. **Plugin Registry**: Register components in `Registry[T]` instances for dynamic lookup during configuration parsing.

---

## 7. Current Architecture Limitations & Known Debt (v0.1.0 Snapshot)

1. **`athena.core.runner` Location**: `runner.py` is physically located in `src/athena/core/runner.py`, causing `athena.core.__init__.py` to import higher-level modules (`athena.config`, `athena.data`, etc.). *[Tracked in ENG-01]*.
2. **Hardcoded Runner Components**: `PipelineRunner.execute_experiment` hardcodes default feature transformers and strategy classes rather than dynamically inspecting `ExperimentConfig` via `Registry`. *[Tracked in ENG-02]*.
3. **Silent Leakage Audit Exception Catch**: `FeaturePipeline._verify_zero_leakage()` contains an unhandled `except Exception: pass` block. *[Tracked in ENG-03]*.
4. **Scalar Loop Performance**: Feature transformers utilize Python `for` loops across bar indices instead of vectorized sliding window array operations. *[Tracked in ENG-06]*.
