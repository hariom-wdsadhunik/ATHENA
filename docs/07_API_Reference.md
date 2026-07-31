# ATHENA v2 — Public API Reference Specification

**Document Version:** v2.0.0  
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
6. [Data Loader API (`athena.data.loader`)](#6-data-loader-api-athenadataloader)
7. [Data Cleaner API (`athena.data.cleaner`)](#7-data-cleaner-api-athenadatacleaner)
8. [Feature Engine API (`athena.features`)](#8-feature-engine-api-athenafeatures)
9. [Strategy SDK API (`athena.strategy`)](#9-strategy-sdk-api-athenastrategy)
10. [Simulator API (`athena.simulation`)](#10-simulator-api-athenasimulation)
11. [Validation API (`athena.validation`)](#11-validation-api-athenavalidation)
12. [Reporting API (`athena.reporting`)](#12-reporting-api-athenareporting)
13. [Storage API (`athena.storage`)](#13-storage-api-athenastorage)
14. [Cross References](#14-cross-references)
15. [Revision History](#15-revision-history)
16. [Future Improvements](#16-future-improvements)

---

## 3. Core Infrastructure API (`athena.core`)

### 3.1 `AthenaError` & Exception Hierarchy
* **Package**: `athena.core.exceptions`
* **Purpose**: Root exception class and module-specific exception hierarchy with contextual metadata dict support.

### 3.2 `Registry[T]`
* **Package**: `athena.core.registry`
* **Purpose**: Generic thread-safe component registry for dynamic lookup without circular dependencies.

### 3.3 `Result[T, E]` (`Ok[T]`, `Err[E]`)
* **Package**: `athena.core.result`
* **Purpose**: Monadic success/failure result type for functional error handling without throwing exceptions.

### 3.4 `EventBus` & `Event`
* **Package**: `athena.core.events`
* **Purpose**: Synchronous in-memory event bus and immutable event payload for pipeline decoupling.

---

## 4. Canonical Domain Models API (`athena.models`)

### 4.1 Market Domain Models
* **Package**: `athena.models.market`
* **Models**: `Candle`, `Dataset`, `Order`, `Trade`, `Position`
* **Policy**: Immutable (`frozen=True`) Pydantic v2 models with price/date bound validation rules and `.to_dict()` serialization.

### 4.2 Research Domain Models
* **Package**: `athena.models.research`
* **Models**: `Feature`, `Signal`, `Hypothesis`, `Experiment`, `Metric`, `ValidationResult`, `Report`
* **Policy**: Immutable (`frozen=True`) Pydantic v2 models with weight allocation bounds `[-1.0, 1.0]`, PSR/DSR probability bounds `[0.0, 1.0]`, and `.to_dict()` serialization.

---

## 5. Configuration API (`athena.config`)

### 3.1 `ExperimentConfig`
* **Package**: `athena.config.schema`
* **Purpose**: Frozen Pydantic configuration model validating an entire quantitative experiment specification.

#### Attributes
* `experiment_id`: `str` — Unique UUIDv4 identifier for the experiment run.
* `dataset_config`: `DatasetConfig` — Parameters for data loading and cleaning.
* `feature_config`: `FeatureConfig` — Specification of feature transformers.
* `strategy_config`: `StrategyConfig` — Strategy class name and parameters.
* `simulation_config`: `SimulationConfig` — Initial capital, fees, slippage parameters.
* `validation_config`: `ValidationConfig` — Confidence levels and benchmark Sharpe ratio.

#### Methods
##### `from_yaml(file_path: str | Path) -> ExperimentConfig`
* **Inputs**:
  * `file_path`: `str | Path` — Absolute or relative path to the YAML configuration file.
* **Outputs**: `ExperimentConfig` — Validated, immutable configuration instance.
* **Exceptions**:
  * `FileNotFoundError` — Raised if `file_path` does not exist.
  * `ValidationError` — Raised if YAML schema violates type or constraint rules.
* **Usage Example**:
```markdown
config = ExperimentConfig.from_yaml("configs/experiment_001.yaml")
```

---

## 4. Data Loader API (`athena.data.loader`)

### 4.1 `DataLoader`
* **Package**: `athena.data.loader`
* **Purpose**: Ingests raw financial time-series data into memory as strongly-typed PyArrow tables.

#### Methods
##### `load_ohlcv(source_uri: str, symbol: str, start_date: datetime, end_date: datetime) -> pyarrow.Table`
* **Inputs**:
  * `source_uri`: `str` — Path or URI to raw data storage (e.g., `data/raw/ohlcv.parquet`).
  * `symbol`: `str` — Ticker symbol (e.g., `"BTC-USDT"`).
  * `start_date`: `datetime` — UTC start boundary (inclusive).
  * `end_date`: `datetime` — UTC end boundary (inclusive).
* **Outputs**: `pyarrow.Table` — PyArrow Table matching the OHLCV schema defined in [05_Technical_Requirements.md](05_Technical_Requirements.md).
* **Exceptions**:
  * `DataIngestionError` — Raised if source file is corrupted or unreadable.
  * `SchemaMismatchError` — Raised if source data columns fail schema validation.
  * `DateRangeBoundsError` — Raised if requested date range has no overlapping records.
* **Usage Example**:
```markdown
loader = DataLoader()
data_table = loader.load_ohlcv(
    source_uri="data/raw/crypto_1m.parquet",
    symbol="BTC-USDT",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    end_date=datetime(2025, 12, 31, tzinfo=timezone.utc)
)
```

---

## 5. Data Cleaner API (`athena.data.cleaner`)

### 5.1 `DataCleaner`
* **Package**: `athena.data.cleaner`
* **Purpose**: Sanitizes raw time-series data without mutating source records.

#### Methods
##### `clean_ohlcv(table: pyarrow.Table, fill_method: str = "forward") -> pyarrow.Table`
* **Inputs**:
  * `table`: `pyarrow.Table` — Raw OHLCV PyArrow Table.
  * `fill_method`: `str` — Imputation strategy for missing bars (`"forward"`, `"zero_volume"`). Default: `"forward"`.
* **Outputs**: `pyarrow.Table` — Cleaned, continuous time-series table.
* **Exceptions**:
  * `DataCleaningError` — Raised if non-positive prices or monotonic timestamp violations cannot be reconciled.
  * `ValueError` — Raised if an unsupported `fill_method` is specified.
* **Usage Example**:
```markdown
cleaner = DataCleaner()
cleaned_table = cleaner.clean_ohlcv(data_table, fill_method="forward")
```

---

## 6. Feature Engine API (`athena.features`)

### 6.1 `FeaturePipeline`
* **Package**: `athena.features.pipeline`
* **Purpose**: Orchestrates feature transformation instances, guaranteeing zero temporal data leakage.

#### Methods
##### `transform(table: pyarrow.Table, transformers: list[AbstractFeatureTransformer]) -> FeatureMatrix`
* **Inputs**:
  * `table`: `pyarrow.Table` — Cleaned OHLCV market data.
  * `transformers`: `list[AbstractFeatureTransformer]` — Sequence of configured feature transformer objects.
* **Outputs**: `FeatureMatrix` — Immutable wrapper around PyArrow/NumPy feature table.
* **Exceptions**:
  * `LookAheadLeakageError` — Raised if a transformer attempts to access future indices $t + k$.
  * `FeatureCalculationError` — Raised if mathematical division by zero or NaN propagation fails safety thresholds.
* **Usage Example**:
```markdown
pipeline = FeaturePipeline()
feature_matrix = pipeline.transform(
    table=cleaned_table,
    transformers=[FractionalDiffTransformer(d=0.4), RollingVolatilityTransformer(window=20)]
)
```

---

## 7. Strategy SDK API (`athena.strategy`)

### 7.1 `AbstractStrategy`
* **Package**: `athena.strategy.base`
* **Purpose**: Abstract base class for defining quantitative alpha generation algorithms.

#### Abstract Methods
##### `generate_signals(feature_matrix: FeatureMatrix) -> SignalDataFrame`
* **Inputs**:
  * `feature_matrix`: `FeatureMatrix` — Complete calculated feature set up to current time step.
* **Outputs**: `SignalDataFrame` — Structured signals containing target position weights $\in [-1.0, 1.0]$.
* **Exceptions**:
  * `StrategyExecutionError` — Raised if signal logic produces invalid bounds or NaNs.
* **Usage Example**:
```markdown
class MeanReversionStrategy(AbstractStrategy):
    def generate_signals(self, feature_matrix: FeatureMatrix) -> SignalDataFrame:
        # Strategy logic yielding signal dataframe
        pass
```

---

## 8. Simulator API (`athena.simulation`)

### 8.1 `Simulator`
* **Package**: `athena.simulation.engine`
* **Purpose**: Executes backtest simulation with realistic market drag modeling.

#### Methods
##### `run_simulation(market_data: pyarrow.Table, signals: SignalDataFrame, drag_model: AbstractDragModel) -> SimulationResult`
* **Inputs**:
  * `market_data`: `pyarrow.Table` — OHLCV market prices.
  * `signals`: `SignalDataFrame` — Target position allocations.
  * `drag_model`: `AbstractDragModel` — Slippage and fee calculation model.
* **Outputs**: `SimulationResult` — Object containing equity curve, trade log, and portfolio state history.
* **Exceptions**:
  * `SimulationError` — Raised if portfolio state experiences catastrophic loss or invalid position sizes.
* **Usage Example**:
```markdown
simulator = Simulator(initial_capital=100000.0)
sim_result = simulator.run_simulation(
    market_data=cleaned_table,
    signals=signals,
    drag_model=LinearSlippageModel(fee_rate=0.0005, slippage_coeff=0.0001)
)
```

---

## 9. Validation API (`athena.validation`)

### 9.1 `StatisticalValidator`
* **Package**: `athena.validation.statistical`
* **Purpose**: Evaluates backtest performance metrics against formal statistical hypothesis controls.

#### Methods
##### `evaluate(sim_result: SimulationResult, trials_count: int = 1) -> ValidationReport`
* **Inputs**:
  * `sim_result`: `SimulationResult` — Completed simulation output.
  * `trials_count`: `int` — Total number of strategy parameter trials attempted ($N$). Default: `1`.
* **Outputs**: `ValidationReport` — Object containing PSR, DSR, p-values, and pass/fail decision.
* **Exceptions**:
  * `ValidationError` — Raised if return series length is insufficient for kurtosis/skewness calculation.
* **Usage Example**:
```markdown
validator = StatisticalValidator(benchmark_sharpe=0.0, confidence_level=0.95)
val_report = validator.evaluate(sim_result, trials_count=50)
print(val_report.deflated_sharpe_ratio)
```

---

## 10. Reporting API (`athena.reporting`)

### 10.1 `ReportGenerator`
* **Package**: `athena.reporting.tearsheet`
* **Purpose**: Compiles validation and simulation outputs into standalone HTML/PDF research tearsheets.

#### Methods
##### `generate_tearsheet(val_report: ValidationReport, output_path: str | Path) -> Path`
* **Inputs**:
  * `val_report`: `ValidationReport` — Completed validation report.
  * `output_path`: `str | Path` — Target file path for the generated report.
* **Outputs**: `Path` — Absolute path to written report file.
* **Exceptions**:
  * `ReportingError` — Raised if rendering template engine encounters formatting errors.
* **Usage Example**:
```markdown
reporter = ReportGenerator()
report_file = reporter.generate_tearsheet(val_report, "artifacts/reports/exp_001.html")
```

---

## 11. Storage API (`athena.storage`)

### 11.1 `StorageRepository`
* **Package**: `athena.storage.repository`
* **Purpose**: Persists and retrieves experiment artifacts with cryptographic SHA-256 integrity verification.

#### Methods
##### `save_artifact(artifact: ExperimentArtifact, base_dir: str | Path) -> str`
* **Inputs**:
  * `artifact`: `ExperimentArtifact` — Container with config, features, results, and reports.
  * `base_dir`: `str | Path` — Destination directory.
* **Outputs**: `str` — SHA-256 cryptographic digest string of saved artifact package.
* **Exceptions**:
  * `StorageError` — Raised if disk write permission or serialization fails.
* **Usage Example**:
```markdown
storage = StorageRepository()
sha256_hash = storage.save_artifact(artifact, base_dir="artifacts/experiments")
```

---

## 12. Core Engine API (`athena.core`)

### 12.1 `PipelineRunner`
* **Package**: `athena.core.runner`
* **Purpose**: Top-level orchestrator executing the end-to-end quantitative research lifecycle.

#### Methods
##### `execute_experiment(config_path: str | Path) -> ExperimentArtifact`
* **Inputs**:
  * `config_path`: `str | Path` — Path to YAML experiment configuration file.
* **Outputs**: `ExperimentArtifact` — Complete generated research bundle.
* **Exceptions**:
  * `AthenaEngineError` — Master exception encapsulating pipeline stage failures.
* **Usage Example**:
```markdown
runner = PipelineRunner()
artifact = runner.execute_experiment("configs/experiment_001.yaml")
```

---

## 13. Cross References

* [01_Constitution.md](01_Constitution.md) — System tenets governing API immutability.
* [02_Architecture.md](02_Architecture.md) — Architectural placement of public modules.
* [03_Developer_Guide.md](03_Developer_Guide.md) — Type hint and docstring conventions for APIs.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Data schemas consumed by APIs.
* [06_Implementation_Roadmap.md](06_Implementation_Roadmap.md) — Delivery schedule for API implementations.

---

## 14. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial release of public API reference contracts for ATHENA v2. |

---

## 15. Future Improvements

1. Add C++ extension bindings API reference (`athena.fast_sim`) for nanosecond-level event loops.
2. Formulate Async/Await coroutine API reference for non-blocking feature pipeline streams.
