# ATHENA v2 — Public API Reference Specification

**Document Version:** v2.1.0  
**Status:** Approved Public Interface Contract  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document provides the definitive, formal API reference for all public packages, classes, methods, data structures, and exception types in **ATHENA v2**.

It serves as the binding contract for software engineers and AI coding agents when building core modules. Every implementation MUST strictly adhere to the signatures, type specifications, exception rules, and operational contracts specified herein.

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [Core Infrastructure API (`athena.core`)](#3-core-infrastructure-api-athenacore)
4. [Canonical Domain Models API (`athena.models`)](#4-canonical-domain-models-api-athenamodels)
5. [Configuration API (`athena.config`)](#5-configuration-api-athenaconfig)
6. [Data Layer API (`athena.data`)](#6-data-layer-api-athenadata)
7. [Feature Engine API (`athena.features`)](#7-feature-engine-api-athenafeatures)
8. [Strategy SDK API (`athena.strategy`)](#8-strategy-sdk-api-athenastrategy)
9. [Simulator API (`athena.simulation`)](#9-simulator-api-athenasimulation)
10. [Validation & Statistical Engine API (`athena.validation`)](#10-validation--statistical-engine-api-athenavalidation)
11. [Research Report Enhancement Engine API (`athena.reporting`)](#11-research-report-enhancement-engine-api-athenareporting)
12. [Experiment Orchestrator API (`athena.orchestrator`)](#12-experiment-orchestrator-api-athenaorchestrator)
13. [Storage API (`athena.storage`)](#13-storage-api-athenastorage)
14. [CLI Entry Points API (`athena.cli`)](#14-cli-entry-points-api-athenacli)
15. [Cross References](#15-cross-references)
16. [Revision History](#16-revision-history)

---

## 3. Core Infrastructure API (`athena.core`)

### 3.1 `AthenaError` & Exception Hierarchy
* **Package**: `athena.core.exceptions`
* **Purpose**: Root exception class and module-specific exception hierarchy with contextual metadata dict support.

#### Exception Types
* `AthenaError(message: str, context: dict[str, Any] | None = None)` — Base exception for all ATHENA errors.
* `AthenaConfigurationError` — Invalid YAML schema or missing parameter.
* `AthenaDataError` (`IngestionError`, `CleaningError`, `DateBoundsError`) — Data layer errors.
* `AthenaFeatureError` — Feature extraction and zero-leakage errors.
* `AthenaStrategyError` — Strategy signal bounds or missing column errors.
* `AthenaSimulationError` — Backtest engine execution errors.
* `AthenaValidationError` — Out-of-sample validation errors.
* `AthenaReportingError` — Report rendering and SVG visualization errors.
* `AthenaStorageError` — Parquet persistence or checksum errors.
* `AthenaEngineError` — Master orchestrator execution error.

### 3.2 `Registry[T]`
* **Package**: `athena.core.registry`
* **Purpose**: Generic thread-safe component registry for dynamic lookup without circular dependencies.

### 3.3 `Result[T, E]` (`Ok[T]`, `Err[E]`)
* **Package**: `athena.core.result`
* **Purpose**: Monadic success/failure result type for functional error handling without throwing exceptions.

---

## 4. Canonical Domain Models API (`athena.models`)

### 4.1 Market Domain Models (`athena.models.market`)
* `Candle(timestamp: datetime, symbol: str, open: float, high: float, low: float, close: float, volume: float)` — Immutable market bar model.
* `Dataset(symbol: str, timeframe: TimeFrame, start_date: datetime, end_date: datetime, data: pa.Table)` — Ingested dataset model.
* `Order(order_id: str, symbol: str, side: TradeSide, size: float, execution_type: ExecutionType, timestamp: datetime)` — Order model.
* `Trade(trade_id: str, order_id: str, symbol: str, side: TradeSide, price: float, size: float, fee: float, slippage: float, timestamp: datetime, pnl: float = 0.0, duration: float = 0.0)` — Executed trade model.
* `Position(symbol: str, units: float, entry_price: float, current_price: float, unrealized_pnl: float, realized_pnl: float)` — Position state model.

### 4.2 Research Domain Models (`athena.models.research`)
* `Metric(name: str, value: float, metadata: dict[str, Any] | None = None)` — Performance metric container.
* `ValidationResult(experiment_id: str, probabilistic_sharpe_ratio: float, deflated_sharpe_ratio: float, p_value: float, is_statistically_significant: bool, metrics: list[Metric])` — Statistical validation outcome model.
* `ExperimentResult(config: ExperimentConfig, sim_result: SimulationResult, val_result: ValidationResult, reports: dict[str, Path], execution_time: float)` — Final orchestrator output model.

---

## 5. Configuration API (`athena.config`)

### 5.1 `ExperimentConfig`
* **Package**: `athena.config`
* **Purpose**: Frozen Pydantic configuration model validating an entire quantitative experiment specification.

#### Attributes
* `experiment_id`: `str` — Unique identifier for experiment.
* `researcher`: `str` — Researcher name or identity string.
* `dataset`: `DatasetConfig` — Parameters for data loading (`symbol`, `timeframe`, `source_uri`, `start_date`, `end_date`).
* `feature_pipeline`: `FeatureConfig` — List of `TransformerConfig` entries.
* `strategy`: `StrategyConfig` — Strategy class name and parameters dict.
* `simulation`: `SimulationConfig` — Initial capital and drag model settings.
* `validation`: `ValidationConfig` — Validation mode (`"statistical"`, `"walk_forward"`, `"cpcv"`, `"monte_carlo"`), trials count, confidence level, benchmark Sharpe.

#### Usage Example
```python
from athena.config import ExperimentConfig

config = ExperimentConfig.from_yaml("configs/experiment_001.yaml")
```

---

## 6. Data Layer API (`athena.data`)

### 6.1 `DataLoader` & `DataCleaner`
* **Package**: `athena.data`

#### Methods
* `DataLoader.load_parquet(source_uri: str, symbol: str, start_date: datetime, end_date: datetime) -> pa.Table`
* `DataCleaner.clean_ohlcv(table: pa.Table, fill_method: str = "forward") -> pa.Table`

---

## 7. Feature Engine API (`athena.features`)

### 7.1 `FeaturePipeline`
* **Package**: `athena.features`
* **Purpose**: Orchestrates feature transformation sequence, guaranteeing zero temporal data leakage.

#### Methods
* `transform(table: pa.Table, transformers: list[AbstractFeatureTransformer]) -> pa.Table`

#### Transformers
* `FractionalDiffTransformer(d: float = 0.4, threshold: float = 1e-4)`
* `RollingVolatilityTransformer(window: int = 20)`
* `RollingZScoreTransformer(window: int = 20)`
* `RSITransformer(window: int = 14)`
* `ATRTransformer(window: int = 14)`

---

## 8. Strategy SDK API (`athena.strategy`)

### 8.1 `AbstractStrategy`
* **Package**: `athena.strategy`

#### Implementations
* `MeanReversionStrategy(zscore_col: str = "zscore_20", entry_threshold: float = 2.0)`
* `TrendFollowingStrategy(rsi_col: str = "rsi_14", overbought: float = 70.0, oversold: float = 30.0)`

#### Methods
* `generate_signals(feature_table: pa.Table) -> pa.Table`

---

## 9. Simulator API (`athena.simulation`)

### 9.1 `SimulationEngine` & `SimulationResult`
* **Package**: `athena.simulation`

#### Methods
* `SimulationEngine.run_simulation(market_table: pa.Table, signals_table: pa.Table, initial_capital: float = 100000.0, drag_model: AbstractDragModel | None = None) -> SimulationResult`

#### Drag Models
* `LinearDragModel(fee_rate: float = 0.0005, slippage_rate: float = 0.0001)`

---

## 10. Validation & Statistical Engine API (`athena.validation`)

### 10.1 Validator Registry & Base Validator
* **Package**: `athena.validation`

#### Registry & Factory
* `VALIDATOR_REGISTRY`: Dictionary mapping validation mode strings (`"statistical"`, `"walk_forward"`, `"cpcv"`, `"monte_carlo"`) to validator classes.
* `create_validator(config: ValidationConfig) -> AbstractValidator`

### 10.2 Concrete Validators
1. **`StatisticalValidator(benchmark_sharpe: float = 0.0, confidence_level: float = 0.95)`**:
   - `validate(sim_result: SimulationResult, trials_count: int = 1) -> ValidationResult`
2. **`WalkForwardValidator(mode: str = "rolling", train_size: int = 252, test_size: int = 63, step_size: int = 63)`**:
   - `validate(table: pa.Table, transformers: list[Any], strategy: Any, drag_model: Any, initial_capital: float = 100000.0, ...) -> ValidationResult`
3. **`CPCVValidator(n_groups: int = 6, k_test: int = 2, purge_length: int = 5, embargo_length: int = 5)`**:
   - `validate(table: pa.Table, transformers: list[Any], strategy: Any, drag_model: Any, initial_capital: float = 100000.0, ...) -> ValidationResult`
4. **`MonteCarloValidator(resampler_type: str = "trade_shuffle", iterations: int = 1000, block_size: int = 10, confidence_level: float = 0.95)`**:
   - `validate(table: SimulationResult | pa.Table, benchmark_sharpe: float = 0.0, ...) -> ValidationResult`

### 10.3 Hyperparameter Optimization Engine API (`athena.optimization`)
* **Package**: `athena.optimization`
* **Purpose**: Provides hyperparameter optimization supporting Grid Search, Random Search, Bayesian Optimization (stub for ENG-16), early stopping, parallel execution, deterministic random seeds, and polymorphic factory creation.

#### Base Class & Concrete Optimizers
* `AbstractOptimizer(metric_name="sharpe_ratio", mode="max", early_stopping_rounds=None, min_delta=0.001, n_jobs=1, seed=42)`
* `GridSearchOptimizer(AbstractOptimizer)` — Exhaustive Cartesian grid optimizer.
* `RandomSearchOptimizer(n_iter=10, AbstractOptimizer)` — Deterministic random search optimizer.
* `BayesianOptimizer(AbstractOptimizer)` — Stub interface raising `NotImplementedError` for ENG-16.

#### Registry & Factory
* `OPTIMIZER_REGISTRY`: Dictionary mapping `"grid"`, `"random"`, `"bayesian"` to optimizer classes.
* `create_optimizer(config: OptimizationConfig | dict[str, Any]) -> AbstractOptimizer`

#### Result & Trial Containers
* `OptimizationTrial(trial_id: int, parameters: dict[str, Any], metric_score: float, execution_time: float, status: str)`
* `OptimizationResult(best_trial: OptimizationTrial, best_parameters: dict[str, Any], best_score: float, all_trials: list[OptimizationTrial], total_trials: int, execution_time: float, search_space_size: int, metadata: dict[str, Any])`

---

## 11. Research Report Enhancement Engine API (`athena.reporting`)

### 11.1 `ResearchReportEngine`
* **Package**: `athena.reporting`
* **Purpose**: Master facade for generating institutional research reports (Markdown, HTML Tearsheet, JSON).

#### Methods
* `generate_report_data(config: ExperimentConfig, sim_result: SimulationResult, val_result: ValidationResult, dataset_metadata: dict[str, Any] | None = None, feature_metadata: dict[str, Any] | None = None, execution_time: float = 0.0, dataset_table: pa.Table | None = None) -> EnhancedReportData`
* `generate_reports(config: ExperimentConfig, sim_result: SimulationResult, val_result: ValidationResult, output_dir: str | Path, ...) -> dict[str, Path]`

### 11.2 Support Classes
* `SVGVisualizer`: Generates pure SVG charts (`generate_equity_curve_svg`, `generate_drawdown_svg`, `generate_monthly_heatmap_svg`, `generate_return_distribution_svg`, `generate_trade_duration_svg`, `generate_rolling_sharpe_svg`).
* `EnhancedReportBuilder`: Assembles `EnhancedReportData` Pydantic root model.
* `MarkdownReportRenderer`, `HTMLReportRenderer`, `JSONReportRenderer`: Polymorphic renderers deriving from `AbstractReportRenderer`.

---

## 12. Experiment Orchestrator API (`athena.orchestrator`)

### 12.1 `ExperimentOrchestrator`
* **Package**: `athena.orchestrator`
* **Purpose**: Coordinates end-to-end research lifecycle execution.

#### Methods
* `run_experiment(config: ExperimentConfig | str | Path, output_dir: str | Path = "artifacts") -> ExperimentResult`

#### Usage Example
```python
from athena.orchestrator import ExperimentOrchestrator

orchestrator = ExperimentOrchestrator()
result = orchestrator.run_experiment("configs/experiment_001.yaml", output_dir="artifacts/")
print(f"Sharpe Ratio: {result.sim_result.sharpe_ratio:.2f}")
```

---

## 13. Storage API (`athena.storage`)

### 13.1 `StorageRepository`
* **Package**: `athena.storage`

#### Methods
* `save_artifact(experiment_id: str, config_dict: dict[str, Any], metrics_dict: dict[str, Any], base_dir: str | Path) -> str`
* `load_artifact(experiment_id: str, base_dir: str | Path) -> dict[str, Any]`

---

## 14. CLI Entry Points API (`athena.cli`)

### 14.1 CLI Commands (`athena.cli`)
- `athena run --config <path> [--output <dir>]` — Run experiment lifecycle.
- `athena validate-config --config <path>` — Validate configuration YAML.
- `athena version` — Output platform version string (`ATHENA Quantitative Research Laboratory v2.0.0`).

---

## 15. Cross References

* [01_Constitution.md](01_Constitution.md) — System tenets governing API immutability.
* [02_Architecture.md](02_Architecture.md) — Layered architecture enforcing import rules.
* [03_Developer_Guide.md](03_Developer_Guide.md) — Code formatting and type annotation rules.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Functional specifications.

---

## 16. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial public API specification release for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization across all 9-level architecture APIs. |
