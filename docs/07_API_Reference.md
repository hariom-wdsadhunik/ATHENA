# ATHENA v1.0 — Public API Reference Specification

**Document Version:** v1.0.0
**Status:** Approved Public Interface Contract (Release-Ready Candidate)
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
15. [Workspace REST & WebSocket API (`athena.workspace.server`)](#15-workspace-rest--websocket-api-athenaworkspaceserver)
16. [Cross References](#16-cross-references)
17. [Revision History](#17-revision-history)

---

## 3. Core Infrastructure API (`athena.core`)

### 3.1 `AthenaError` & Exception Hierarchy
* **Package**: `athena.core.exceptions`
* **Purpose**: Root exception class and module-specific exception hierarchy with contextual metadata dict support.

#### Exception Types
* `AthenaError(message: str, context: dict[str, Any] | None = None)` — Base exception for all ATHENA errors.
* `AthenaConfigurationError` — Invalid YAML schema or missing parameter.
* `AthenaDataError` / `DataError` (`DataIngestionError`, `DataCleaningError`, `DataBoundsError`, `DatasetUnavailableError`) — Data, ingestion, and corpus availability errors.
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
* **Package**: `athena.reporting.engine`
* **Purpose**: Master facade for generating institutional research reports (Markdown, HTML Tearsheet, JSON) for single backtests.

#### Methods
* `generate_report_data(config: ExperimentConfig, sim_result: SimulationResult, val_result: ValidationResult, dataset_metadata: dict[str, Any] | None = None, feature_metadata: dict[str, Any] | None = None, execution_time: float = 0.0, dataset_table: pa.Table | None = None) -> EnhancedReportData`
* `generate_reports(config: ExperimentConfig, sim_result: SimulationResult, val_result: ValidationResult, output_dir: str | Path, ...) -> dict[str, Path]`

### 11.2 `SVGVisualizer`
* **Package**: `athena.reporting.visualizer`
* **Purpose**: Zero-dependency pure-Python vector SVG chart generator for backtests, statistical validation, and sweep diagnostics.

#### Constructor
* `__init__(width: int = 800, height: int = 400) -> None`

#### Core Chart Generation Methods
* `generate_equity_curve_svg(equity: np.ndarray) -> str` — Render cumulative portfolio equity curve.
* `generate_drawdown_curve_svg(equity: np.ndarray) -> str` — Render underwater drawdown percentage curve.
* `generate_monthly_heatmap_svg(equity: np.ndarray, timestamps: list[str] | None = None) -> str` — Render calendar-month return heatmap compounded strictly from calendar-month closing equity deltas using UTC timestamps.
* `generate_return_distribution_svg(returns: np.ndarray) -> str` — Render frequency distribution histogram of returns.
* `generate_trade_duration_svg(trade_durations: np.ndarray | None = None) -> str` — Render trade duration distribution.
* `generate_rolling_sharpe_svg(returns: np.ndarray, window: int = 60) -> str` — Render rolling window Sharpe ratio timeline.

#### Diagnostic Validation Chart Methods (ENG-12)
* `generate_walk_forward_folds_svg(fold_results: list[Any]) -> str` — Render Walk-Forward train/test window partition timeline across folds.
* `generate_walk_forward_equity_svg(fold_results: list[Any]) -> str` — Render chained out-of-sample equity curve across Walk-Forward folds.
* `generate_cpcv_paths_svg(path_results: list[Any]) -> str` — Render combinatorial purged cross-validation (CPCV) reconstructed equity paths.
* `generate_cpcv_sharpe_dist_svg(path_sharpes: list[float] | np.ndarray) -> str` — Render frequency histogram of CPCV path Sharpe ratios.
* `generate_monte_carlo_distribution_svg(mc_metrics: dict[str, Any]) -> str` — Render Monte Carlo simulated return distribution with 95% confidence interval bands.
* `generate_sweep_parameter_scatter_svg(trials: list[Any], x_param: str, y_metric: str = "sharpe_ratio") -> str` — Render 2D scatter plot of candidate parameter values against performance metrics.
* `generate_sweep_dsr_diagnostic_svg(sweep_data: dict[str, Any]) -> str` — Render Deflated Sharpe Ratio (DSR) probabilistic diagnostic gauge with qualitative confidence thresholds ($P < 0.50$, $0.50 \le P < 0.95$, $P \ge 0.95$). DSR is strictly formatted as probability $P \in [0, 1]$.
* `generate_all_visualizations(report_data: EnhancedReportData) -> dict[str, str]` — Convenience method rendering all standard backtest charts.

#### Utility & Decimation Methods
* `decimate_min_max(series: np.ndarray, max_points: int = 1000) -> tuple[np.ndarray, np.ndarray]` — Deterministic two-pass min-max downsampling preserving peak and trough extrema without analytical distortion.
* `render_unavailable_card(title: str, reason: str, width: int = 800, height: int = 400) -> str` — Fail-closed SVG warning card for unavailable or insufficient data.

### 11.3 Sweep Reporting Engine (`athena.reporting.sweep`)
* **Package**: `athena.reporting.sweep`
* **Purpose**: Generates standalone HTML tearsheets, Markdown executive summaries, and structured JSON exports for multi-experiment parameter sweeps.

#### `SweepReportBuilder`
* `__init__(visualizer: SVGVisualizer | None = None) -> None`
* `build(sweep_result: SweepResult, strategy_name: str = "MultiCandidateStrategy", symbol: str = "PORTFOLIO", timeframe: str = "1d") -> SweepReportData` — Assemble validated `SweepReportData` root model from orchestrated sweep results.

#### `SweepReportGenerator`
* `__init__(builder: SweepReportBuilder | None = None) -> None`
* `generate_html_report(data: SweepReportData, output_path: str | Path) -> Path` — Render standalone HTML tearsheet (`sweep_tearsheet.html`) with embedded vector SVG charts and strict CSP header enforcement.
* `generate_markdown_report(data: SweepReportData, output_path: str | Path) -> Path` — Render comprehensive Markdown summary report (`sweep_report.md`).
* `generate_json_report(data: SweepReportData, output_path: str | Path) -> Path` — Export complete structured JSON report (`sweep_report.json`).
* `generate_sweep_reports(sweep_result: SweepResult, output_dir: str | Path, strategy_name: str = "MultiCandidateStrategy", symbol: str = "PORTFOLIO", timeframe: str = "1d") -> dict[str, Path]` — Generate all three formats into target directory.

### 11.4 Support Renderers & Models
* `EnhancedReportBuilder`: Assembles `EnhancedReportData` Pydantic model.
* `MarkdownReportRenderer`, `HTMLReportRenderer`, `JSONReportRenderer`: Polymorphic renderers deriving from `AbstractReportRenderer`.

---

## 12. Experiment Orchestration APIs

### 12.1 Single Experiment Orchestrator (`athena.orchestrator`)
* **Package**: `athena.orchestrator`
* **Purpose**: Coordinates single-experiment research lifecycle execution.

#### Methods
* `run_experiment(config: ExperimentConfig | str | Path, output_dir: str | Path = "artifacts") -> ExperimentResult`

#### Usage Example
```python
from athena.orchestrator import ExperimentOrchestrator

orchestrator = ExperimentOrchestrator()
result = orchestrator.run_experiment("configs/experiment_001.yaml", output_dir="artifacts/")
print(f"Sharpe Ratio: {result.sim_result.sharpe_ratio:.2f}")
```

### 12.2 Multi-Experiment Sweep Orchestrator (`athena.orchestration`)
* **Package**: `athena.orchestration`
* **Purpose**: High-dimensional hyperparameter sweep orchestrator supporting Grid and Random exploration with Deflated Sharpe Ratio (DSR) multiple-testing correction, crash recovery, and catalog integration.

#### `MultiExperimentOrchestrator`
* **Module**: `athena.orchestration.engine`
* **Constructor**:
  ```python
  MultiExperimentOrchestrator(
      output_base_dir: str | Path = "artifacts/sweeps",
      trial_artifacts_dir: str | Path = "artifacts",
      event_bus: EventBus | None = None,
  ) -> None
  ```
* **Methods**:
  * `run_sweep(config: SweepConfig, resume: bool = False) -> SweepResult` — Execute sweep sequentially. When `resume=True`, verifies SHA-256 configuration digest before resuming.

#### Sweep Configuration & Models (`athena.orchestration.models`)
* `SweepConfig`: Immutable frozen Pydantic model defining sweep parameters.
  * Fields: `sweep_id: str`, `base_config: ExperimentConfig | dict[str, Any] | str | Path`, `search_type: Literal["grid", "random"]`, `search_space: dict[str, Any]`, `n_trials: int = 10`, `random_seed: int = 42`, `metric_name: str = "sharpe_ratio"`, `mode: Literal["max", "min"] = "max"`, `max_failure_rate: float = 0.05`, `consecutive_failure_limit: int = 5`, `min_trials_for_failure_rate: int = 20`, `per_trial_timeout_seconds: float = 60.0`, `sweep_timeout_seconds: float = 7200.0`, `allow_extended_trials: bool = False`, `is_autonomous: bool = False`, `operator_identity: str | None = None`, `tags: list[str] = []`.
  * Class Methods: `from_yaml(file_path: str | Path, allow_extended_trials: bool = False) -> SweepConfig`, `to_yaml(file_path: str | Path) -> None`.
* `TrialResult`: Frozen Pydantic model for an individual trial.
  * Fields: `trial_id: str`, `trial_index: int`, `parameters: dict[str, Any]`, `status: TrialStatus`, `nominal_sharpe: float | None`, `metrics: dict[str, float]`, `duration_seconds: float`, `error_type: str | None`, `error_message: str | None`, `stack_trace: str | None`, `artifact_path: str | None`.
* `SweepResult`: Master result container for the completed or aborted sweep.
  * Fields: `sweep_id: str`, `status: SweepStatus`, `search_type: str`, `search_seed: int`, `configuration_digest: str`, `n_planned: int`, `n_attempted: int`, `n_successful: int`, `n_failed: int`, `n_valid_sharpe: int`, `trials_count: int`, `best_trial_id: str | None`, `best_nominal_sharpe: float | None`, `best_dsr: float | None`, `sharpe_variance: float | None`, `dsr_reliable: bool`, `diagnostic: str | None`, `is_statistically_significant: bool`, `validation_status: str`, `total_duration_seconds: float`, `abort_reason: str | None`, `extended_trials_authorized: bool`, `operator_identity: str | None`, `manifest_path: str`, `checkpoint_path: str`, `trials: list[TrialResult]`.
* Constants: `MAX_ORCHESTRATION_TRIALS = 500`, `ABSOLUTE_MAX_TRIALS = 2000`, `DEFAULT_CONSECUTIVE_FAILURE_LIMIT = 5`, `DEFAULT_MAX_FAILURE_RATE = 0.05`, `DEFAULT_MIN_TRIALS_FOR_FAILURE_RATE = 20`.
* Enums:
  * `TrialStatus(StrEnum)`: `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`.
  * `SweepStatus(StrEnum)`: `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `ABORTED`.

#### Orchestration Exceptions (`athena.orchestration.exceptions`)
* `OrchestrationError(AthenaError)` — Base exception for all orchestration errors.
* `SweepGuardrailError(OrchestrationError)` — Raised when trial limits, autonomous ceilings, or empty search spaces are violated.
* `SweepResumeError(OrchestrationError)` — Raised when resume fails configuration digest or checkpoint integrity checks.
* `SweepCircuitBreakerError(OrchestrationError)` — Raised when execution halts due to consecutive failures or error rate thresholds.
* `SweepTimeoutError(OrchestrationError)` — Raised when trial or sweep execution exceeds allocated timeouts.

#### Checkpoint Manager (`athena.orchestration.checkpoint`)
* `SweepCheckpointManager(sweep_dir: Path)`
  * `save_checkpoint(...) -> Path` — Atomically write `checkpoint.json` using `.tmp` and atomic rename.
  * `load_checkpoint_for_resume(expected_digest: str) -> dict[str, Any]` — Load and validate existing checkpoint against configuration digest.
  * `append_trial_result(trial: TrialResult) -> None` — Append individual trial result line to `trials.jsonl`.
  * `read_recorded_trials() -> list[TrialResult]` — Read all recorded trial results from `trials.jsonl`.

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
- `athena run --config <path> [--output <dir>]` — Run end-to-end single experiment lifecycle.
- `athena validate-config <path>` — Validate YAML configuration file against Pydantic schema.
- `athena version` — Output platform version string (`ATHENA Quantitative Research Laboratory v{__version__}`).
- `athena workspace [--host 127.0.0.1] [--port 8080]` — Launch FastAPI workspace server.
- `athena sweep --config <path> [--output <dir>] [--allow-extended-trials] [--resume]` — Execute multi-experiment hyperparameter optimization sweep (ENG-11).
  - `--config / -c <path>`: Required. Path to YAML sweep specification file (`SweepConfig`).
  - `--output / -o <dir>`: Optional. Base output directory for sweep artifacts (default: `artifacts/sweeps`).
  - `--allow-extended-trials`: Optional flag. Operator authorization required to execute between 501 and 2,000 trials.
  - `--resume / -r`: Optional flag. Resume interrupted sweep from `checkpoint.json` after verifying cryptographic SHA-256 configuration digest.
  - Exit Behavior: Returns code `0` on successful completion; exits with code `1` upon invalid configuration, circuit breaker tripping, or unhandled errors.

---

## 15. Workspace REST & WebSocket API Specification (`athena.workspace.server`)

The ATHENA Workspace Server (`src/athena/workspace/server/app.py`) provides a comprehensive REST and WebSocket interface for client research applications, browser SPAs, and automation agents. The server runs via Uvicorn, strictly bound to loopback `127.0.0.1:8000` for secure private host operation.

### 15.1 Platform Health & Monitoring
* **`GET /api/v1/health`**
  * **Purpose**: System health and readiness check for deployment monitoring and orchestrators.
  * **Response**: `{"status": "healthy", "version": "2.0.0", "environment": "production", "experiments_count": int}`
* **`GET /api/v1/dashboard/stats`**
  * **Purpose**: Aggregate KPI metrics across datasets, campaigns, experiments, and knowledge graph entities.
  * **Response**: `DashboardStatsResponse(datasets_count, experiments_count, campaigns_count, total_trades, profitable_strategies_pct, avg_sharpe_ratio, knowledge_nodes_count, contradictions_count)`

### 15.2 Dataset Management API (`/api/v1/datasets`)
* **`GET /api/v1/datasets`**
  * **Purpose**: List all registered market datasets with optional filtering.
  * **Query Parameters**: `symbol: str | None`, `timeframe: str | None`, `limit: int = 50`, `offset: int = 0`
  * **Response**: `list[DatasetSummaryResponse]` with `dataset_id`, `symbol`, `timeframe`, `start_date`, `end_date`, `row_count`, `health_score`, `status`, `research_eligible`.
* **`GET /api/v1/datasets/corpus`**
  * **Purpose**: Retrieve the authoritative 24-cell Target Quantitative Research Corpus Matrix manifest.
  * **Response**: `CorpusManifest` (`version`, `total_cells=24`, `available_count=18`, `unavailable_count=6`, `matrix: dict[str, dict[str, CorpusCellStatus]]`).
* **`GET /api/v1/datasets/health`**
  * **Purpose**: Platform-wide dataset health summary, storage usage, and integrity metrics.
* **`POST /api/v1/datasets/import`**
  * **Purpose**: Ingest and register a raw MT5 CSV export into the immutable Parquet lake.
  * **Form Data**: `file: UploadFile`, `symbol: str`, `timeframe: str`
  * **Error Handling**: Fails closed with `DataIngestionError` (HTTP 400) if the source file is empty (0 bytes) or fails schema validation.
* **`GET /api/v1/datasets/{dataset_id}`**
  * **Purpose**: Retrieve full immutable metadata for a registered dataset.
  * **Error Handling**: HTTP 404 if dataset ID not found.
* **`DELETE /api/v1/datasets/{dataset_id}`**
  * **Purpose**: Safely deregister a dataset and archive associated Parquet/metadata assets.
* **`GET /api/v1/datasets/{dataset_id}/preview`**
  * **Purpose**: Fetch top $N$ rows of clean OHLCV candle records for table visualization.
  * **Query Parameters**: `limit: int = 100`
* **`GET /api/v1/datasets/{dataset_id}/statistics`**
  * **Purpose**: Compute descriptive statistical summary (returns distribution, volatility, drawdown statistics).
* **`GET /api/v1/datasets/{dataset_id}/validation`**
  * **Purpose**: Retrieve structural validation audit report (gaps, duplicate timestamps, monotonic ordering).
* **`GET /api/v1/datasets/{dataset_id}/exploration`**
  * **Purpose**: Detailed temporal exploration metrics (session coverage ratios, hourly activity distributions).

### 15.3 Research Campaign API (`/api/v1/campaigns`)
* **`GET /api/v1/campaigns`**
  * **Purpose**: List all research campaigns with status, objective, and execution progress.
  * **Response**: `list[CampaignSummaryResponse]`
* **`POST /api/v1/campaigns`**
  * **Purpose**: Instantiate and queue a new multi-experiment research campaign.
  * **Request**: `CreateCampaignRequest(name, description, hypothesis, strategy_name, dataset_id, parameter_grid, validation_mode)`
* **`GET /api/v1/campaigns/{campaign_id}`**
  * **Purpose**: Get comprehensive execution state and trial ledger for a specific campaign.
* **`DELETE /api/v1/campaigns/{campaign_id}`**
  * **Purpose**: Archive a campaign and purge temporary worker state.
* **`POST /api/v1/campaigns/{campaign_id}/start`**
  * **Purpose**: Transition campaign to `RUNNING` and launch worker threads.
* **`POST /api/v1/campaigns/{campaign_id}/pause`**
  * **Purpose**: Gracefully pause campaign execution after currently active trials complete.
* **`POST /api/v1/campaigns/{campaign_id}/resume`**
  * **Purpose**: Resume a paused campaign.
* **`POST /api/v1/campaigns/{campaign_id}/cancel`**
  * **Purpose**: Immediately abort running trials and transition campaign to `CANCELLED`.
* **`GET /api/v1/campaigns/{campaign_id}/experiments`**
  * **Purpose**: List all experiment records executed under the specified campaign.
* **`GET /api/v1/campaigns/{campaign_id}/summary`**
  * **Purpose**: Aggregate performance metrics across completed trials (`float | None` metric preservation).
* **`GET /api/v1/campaigns/{campaign_id}/dag`**
  * **Purpose**: Retrieve campaign task execution DAG and dependency nodes.

### 15.4 Experiment Catalog API (`/api/v1/experiments` & `/api/v1/catalog`)
* **`GET /api/v1/experiments`**
  * **Purpose**: List executed experiments from the catalog with optional full-text search.
  * **Query Parameters**: `query: str | None`, `status: str | None`, `limit: int = 50`, `offset: int = 0`
* **`GET /api/v1/experiments/{experiment_id}`**
  * **Purpose**: Retrieve detailed experiment configuration, performance metrics, and artifacts.
* **`POST /api/v1/experiments/compare`**
  * **Purpose**: Perform side-by-side metric comparison across two or more experiment IDs.
  * **Request**: `CompareExperimentsRequest(experiment_ids: list[str])`
* **`GET /api/v1/experiments/{experiment_id}/equity`**
  * **Purpose**: Fetch high-resolution time-series equity curve array for charting.
* **`GET /api/v1/experiments/{experiment_id}/trades`**
  * **Purpose**: Retrieve simulated trade execution records with execution prices and slippage.
* **`GET /api/v1/experiments/{experiment_id}/report`**
  * **Purpose**: Retrieve generated report metadata and artifact disk paths.
* **`GET /api/v1/catalog/records`**
  * **Purpose**: Query raw catalog records from `artifacts/catalog/registry.json`.
* **`GET /api/v1/catalog/records/{experiment_id}`**
  * **Purpose**: Fetch individual catalog record.
* **`GET /api/v1/catalog/pareto`**
  * **Purpose**: Compute multi-objective Pareto optimal frontier (e.g. Sharpe ratio vs max drawdown).
* **`GET /api/v1/catalog/duplicates`**
  * **Purpose**: Identify duplicate experiments sharing identical configuration SHA-256 hashes.
* **`GET /api/v1/catalog/timeline`**
  * **Purpose**: Chronological timeline of executed research experiments.
* **`POST /api/v1/catalog/compare`**
  * **Purpose**: Deep comparison across catalog records.

### 15.5 Knowledge Graph API (`/api/v1/knowledge`)
* **`GET /api/v1/knowledge/graph`**
  * **Purpose**: Retrieve complete directed knowledge graph topology (`nodes`, `edges`) for SVG visualizer (`graph.js`).
* **`GET /api/v1/knowledge/findings`**
  * **Purpose**: List verified scientific research findings with complete evidence provenance chains.
* **`GET /api/v1/knowledge/contradictions`**
  * **Purpose**: List identified hypothesis contradictions across experiments and datasets.
* **`GET /api/v1/knowledge/summary`**
  * **Purpose**: Graph density, node-type distribution, and topological connectivity statistics.
* **`GET /api/v1/knowledge/search`**
  * **Purpose**: Keyword and entity search across knowledge nodes and attributes.

### 15.6 AI Scientist Subsystem API (`/api/v1/scientist`)
* **`POST /api/v1/scientist/ask`**
  * **Purpose**: Submit ad-hoc quantitative inquiry to the AI Scientist. Grounded via `EvidenceBundle`.
  * **Request**: `ScientistInquiryRequest(query: str, include_citations: bool = True)`
* **`POST /api/v1/scientist/evidence`**
  * **Purpose**: Construct bounded, grounded `EvidenceBundle` from active experiments and findings.
* **`POST /api/v1/scientist/reason`**
  * **Purpose**: Execute grounded scientific reasoning cycle using NVIDIA NIM API or deterministic fallback.
* **`GET /api/v1/scientist/propose`**
  * **Purpose**: Generate structured candidate experiment proposals (`ProposedLLMExperiment`).
* **`POST /api/v1/scientist/plan`**
  * **Purpose**: Formulate multi-stage research plan from existing findings.
* **`GET /api/v1/scientist/contradictions`**
  * **Purpose**: Analyze active knowledge contradictions and generate resolution hypotheses.
* **`GET /api/v1/scientist/settings`**
  * **Purpose**: Retrieve current LLM configuration (provider, model ID, fallback status, secret isolation).

### 15.7 Director & Human-in-the-Loop Governance API (`/api/v1/director`)
* **`GET /api/v1/director/status`**
  * **Purpose**: Current state of the Director autonomous supervision engine (`FSMState`, active campaign).
* **`GET /api/v1/director/roadmap`**
  * **Purpose**: Retrieve high-level research roadmap and milestone progress.
* **`GET /api/v1/director/proposals/pending`**
  * **Purpose**: List pending `ValidatedResearchProposal` items awaiting human approval.
* **`POST /api/v1/director/proposals/approve`**
  * **Purpose**: Submit human approval signature for a research proposal (`HumanApprovalGate`).
* **`POST /api/v1/director/proposals/reject`**
  * **Purpose**: Reject a research proposal with mandatory justification.
* **`POST /api/v1/director/proposals/cancel`**
  * **Purpose**: Cancel a pending proposal request.
* **`POST /api/v1/director/proposals/dispatch`**
  * **Purpose**: Dispatch an approved proposal to `ResearchExecutionEngine` to create and launch a campaign.
* **`POST /api/v1/director/approve`**
  * **Purpose**: Legacy approval submission endpoint.
* **`POST /api/v1/director/monitor`**
  * **Purpose**: Manually trigger an immediate Director supervisory cycle.
* **`POST /api/v1/director/pause/{campaign_id}`**
  * **Purpose**: Issue Director-level pause command for a campaign.
* **`POST /api/v1/director/resume/{campaign_id}`**
  * **Purpose**: Issue Director-level resume command for a campaign.

### 15.8 Research Execution Engine API (`/api/v1/research`)
* **`GET /api/v1/research/jobs`**
  * **Purpose**: List individual research execution jobs with worker status.
* **`GET /api/v1/research/jobs/{job_id}`**
  * **Purpose**: Retrieve real-time progress and logs for a specific research job.
* **`POST /api/v1/research/submit`**
  * **Purpose**: Submit a single experiment job. Enforces fail-closed validation via `DatasetService.validate_for_research()`, aborting immediately if dataset is unavailable.
* **`POST /api/v1/research/jobs/{job_id}/cancel`**
  * **Purpose**: Cancel a running research execution job.
* **`POST /api/v1/research/validate`**
  * **Purpose**: Dry-run validate experiment configuration without executing simulation.
* **`GET /api/v1/research/strategies`**
  * **Purpose**: List registered strategy classes and default parameter schemas from `STRATEGY_REGISTRY`.

### 15.9 Reports & Storage API (`/api/v1/reports` & `/api/v1/storage`)
* **`GET /api/v1/reports/markdown/{experiment_id}`**
  * **Purpose**: Stream the raw executive Markdown research report.
* **`GET /api/v1/reports/tearsheet/{experiment_id}`**
  * **Purpose**: Render the standalone visual HTML tearsheet with embedded vector SVG charts.
* **`GET /api/v1/reports/metrics/{experiment_id}`**
  * **Purpose**: Fetch raw JSON performance metrics for programmatic consumption.
* **`GET /api/v1/reports/sweeps/{sweep_id}`**
  * **Purpose**: Serve pre-generated standalone responsive HTML tearsheet for a multi-experiment sweep (`artifacts/sweeps/{sweep_id}/sweep_tearsheet.html`).
  * **Security**: Enforces strict Content Security Policy (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';`).
  * **Response**: `HTMLResponse` (HTTP 200). Fails with HTTP 400 if `sweep_id` does not match regex `^[A-Za-z0-9_-]+$`, or HTTP 404 if tearsheet not found.
* **`GET /api/v1/reports/sweeps/{sweep_id}/markdown`**
  * **Purpose**: Serve pre-generated Markdown research report summary for a multi-experiment sweep (`artifacts/sweeps/{sweep_id}/sweep_report.md`).
  * **Response**: `PlainTextResponse` (HTTP 200). Fails with HTTP 400 on invalid ID format or HTTP 404 if report not found.
* **`GET /api/v1/storage/artifacts/{experiment_id}`**
  * **Purpose**: List physical artifact files stored on disk for an experiment.
* **`GET /api/v1/storage/artifacts/{experiment_id}/view`**
  * **Purpose**: Stream artifact content (Markdown, JSON, or Parquet metadata) for in-browser inspection.
* **`POST /api/v1/storage/verify/{experiment_id}`**
  * **Purpose**: Re-verify cryptographic SHA-256 checksums and bitwise reproducibility of on-disk artifacts.

### 15.10 Research Intelligence API (`/api/v1/intelligence`)
* **`GET /api/v1/intelligence/leaderboard`**
  * **Purpose**: Multi-metric ranked leaderboard across all completed experiments.
* **`GET /api/v1/intelligence/hypotheses`**
  * **Purpose**: List automated candidate hypotheses generated by intelligence analysis.
* **`GET /api/v1/intelligence/recommendations`**
  * **Purpose**: Algorithmic recommendations for next experiment hyperparameter trials.
* **`GET /api/v1/intelligence/importance/{experiment_id}`**
  * **Purpose**: Feature importance sensitivity analysis scores.
* **`GET /api/v1/intelligence/sensitivity/{experiment_id}`**
  * **Purpose**: Hyperparameter sensitivity response surface evaluations.
* **`GET /api/v1/intelligence/robustness/{experiment_id}`**
  * **Purpose**: Market regime stability and parameter stability evaluation.

### 15.11 Real-Time WebSocket Event Stream (`/ws/events`)
* **`ROUTE /ws/events`**
  * **Protocol**: WebSocket (`ws://127.0.0.1:8000/ws/events`)
  * **Purpose**: High-throughput broadcast of platform events to connected browser UI sessions.
  * **Event Types**:
    * `campaign_progress` — Real-time completed trial counts and current metric updates.
    * `experiment_completed` — Notification of single experiment run completion with SHA-256 hash.
    * `director_state_change` — State machine transition updates (`SUPERVISING`, `AWAITING_APPROVAL`).
    * `system_heartbeat` — Periodic ping/pong liveness verification.

---

## 16. Cross References

* [01_Constitution.md](01_Constitution.md) — System tenets governing API immutability.
* [02_Architecture.md](02_Architecture.md) — Layered architecture enforcing import rules.
* [03_Developer_Guide.md](03_Developer_Guide.md) — Code formatting and type annotation rules.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Functional specifications.

---

## 17. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial public API specification release for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization across all 9-level architecture APIs. |
| **v1.0.0** | 2026-09-15 | Lead Research Systems Engineer | Synchronized full Workspace REST & WebSocket API specification (Section 15, 80+ endpoints), formal 24-cell dataset corpus matrix endpoints, and `DatasetUnavailableError` exception hierarchy for ATHENA v1.0 release-ready candidate. |
| **v1.1.0** | 2026-09-20 | Lead Research Systems Engineer | ENG-36: Synchronized public API reference with completed post-v1.0 implementations: documented `athena.orchestration` package (`MultiExperimentOrchestrator`, `SweepConfig`, models, exceptions, checkpointing), expanded `SVGVisualizer` diagnostic methods, `SweepReportGenerator`, `athena sweep` CLI, and `/api/v1/reports/sweeps/*` REST endpoints. |
