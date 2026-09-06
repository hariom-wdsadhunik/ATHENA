# Changelog

All notable changes to ATHENA v2 will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- **ENG-21**: Completed ATHENA v3 Task 21.3 Structured Scientist LLM Response Contract (`src/athena/scientist/llm/response.py`). Implemented `ScientistLLMResponse` and typed sub-models (`ScientistClaim`, `MetricClaim`, `ModelUncertainty`, `ProposedLLMExperiment`). Enforced schema version validation (`1.0.0`), explicit supporting/contradicting citation IDs, qualitative uncertainty isolation, structured strategy/feature references, proposal separation from execution, deterministic `to_json()`, and 8-scenario simulation generator. Added unit test suite (`tests/unit/test_scientist_llm_response.py`).
- **ENG-20**: Completed ATHENA v3 Task 21.2 Evidence Grounding & EvidenceBundle Serialization Engine (`src/athena/scientist/evidence/`). Implemented immutable `EvidenceBundle` and deterministic `EvidenceBundleBuilder` with strict `float | None` metric preservation, explicit truncation tracking (`BundleBoundsMetadata`), bundle-local citation IDs (`CIT-FND-...`, `CIT-EXP-...`, `CIT-CTR-...`, `CIT-DS-...`, `CIT-STRAT-...`, `CIT-FEAT-...`), provenance aggregation, and strategy/feature registry verification. Added unit test suite (`tests/unit/test_evidence_bundle.py`).
- **ENG-19**: Completed ATHENA v3 Task 21.1 Optional LLM Scientist Provider Interface & Contract Foundation (`src/athena/scientist/llm/`). Implemented `AbstractLLMProvider`, `LLMProviderRequest`, `LLMProviderResponse`, `LLMErrorCategory`, and `LLMOperationalMetadata`. Enforced zero foreign SDK dependencies, total isolation of operational telemetry from backtest metrics, 9 explicit error categories, and pure Pydantic request validation bounds. Added unit test suite (`tests/unit/test_llm_provider_contract.py`).
- **ENG-18**: Completed ATHENA v3 Task 21 Phase 1 Optional LLM Scientist Architecture Audit (`docs/LLM_SCIENTIST_ARCHITECTURE_AUDIT.md`). Audited AI Scientist subsystem, defined `AbstractLLMProvider` interface, `EvidenceBundle` grounding contract, `CitationValidator` post-LLM validation gate, deterministic fallback mechanism, 12 scientific integrity invariants, and 10-phase implementation roadmap.
- **ENG-17**: Implemented ATHENA v3 Task 20 Phase 2 Interactive Knowledge Graph Visualizer (`src/athena/workspace/static/js/components/graph.js`). Supports backend Pydantic contract normalization (`node_id`, `node_type`, `attributes`), SVG concentric radial layout, node type filters, edge type filters, search, zoom/pan controls, dedicated Contradiction Focus Mode, and Node Inspector with lineage provenance tracing. Added unit & REST integration test suite (`tests/unit/test_knowledge_graph_visualizer.py`).
- **ENG-16**: Enforced `float | None` metric availability semantics across `Campaign` and `CampaignSummary` models, `ResearchExecutionEngine`, `ResearchCompletionCallbackHandler`, and REST workspace endpoints. Published audit report `docs/METRIC_INTEGRITY_AUDIT.md`.
- **ENG-15**: Added `update_campaign(campaign)` thread-safe public API to `ResearchExecutionEngine`, `get_request(token)` accessor to `HumanApprovalGate`, and single-use token tracking in `CampaignDispatcherBridge`. Published audit report `docs/AUTONOMOUS_LOOP_REGRESSION_AUDIT.md`.
- **ENG-14**: Implemented ATHENA v3 Sprint 2 Part 5 Campaign Manager (Research Campaign Control Center). Added `Campaign` domain model (`src/athena/models/campaign.py`), `ResearchExecutionEngine` campaign state machine lifecycle (`QUEUED`, `RUNNING`, `PAUSED`, `CANCELLED`), FastAPI workspace REST endpoints (`/api/v1/campaigns`), SPA frontend components (`src/athena/workspace/static/js/components/campaigns.js`), workspace navigation (`src/athena/workspace/static/index.html` & `app.js`), dashboard campaign status metrics, and `test_campaign_execution.py` unit test suite.
- **ENG-10**: Implemented Level 6 Monte Carlo Validation Engine (`MonteCarloValidator`, `MonteCarloResampler`, `MonteCarloResult`). Supports Trade Order Shuffle, i.i.d. Bootstrap, and Politis & Romano (1994) Stationary Bootstrap with geometric block lengths. Calculates aggregate return, max drawdown, Sharpe ratio, PSR, and DSR statistical distributions, percentiles ($P_5, P_{50}, P_{95}$), worst/best case returns, confidence intervals, $P(\text{loss})$, and $P(\text{exceeding target})$. Registered `"monte_carlo"` in `VALIDATOR_REGISTRY` and factory `create_validator()`. Added unit tests in `tests/unit/test_monte_carlo.py` and Hypothesis property tests in `tests/property/test_monte_carlo_properties.py`.
- **ENG-09**: Implemented Level 6 Combinatorial Purged Cross-Validation (CPCV) research engine architecture (`CPCVSplitter`, `CPCVPathReconstructor`, `CPCVValidator`). Supports $\binom{N}{k}$ combinatorial fold generation, temporal purging, post-test embargoing, continuous OOS path reconstruction ($N_{\text{paths}} = \binom{N-1}{k-1}$), and aggregate DSR/PSR statistical significance calculation. Introduced `VALIDATOR_REGISTRY` and factory `create_validator()` allowing `PipelineRunner` to execute statistical, walk-forward, or CPCV validation polymorphically without validator-specific branching logic. Added Hypothesis property tests in `tests/property/test_cpcv_properties.py`.
- **ENG-08**: Implemented Level 6 `WalkForwardValidator` in `athena.validation.walk_forward` supporting `ROLLING`, `ANCHORED`, and `EXPANDING` window policies. Features PyArrow zero-copy slice fold generation, out-of-sample (OOS) equity curve continuous rebasing, aggregate Sharpe ratio / max drawdown calculation, and PSR/DSR hypothesis testing. Added unit tests in `tests/unit/test_walk_forward.py` and Hypothesis property tests in `tests/property/test_walk_forward_properties.py`.
- **ENG-07**: Integrated Property-Based Testing using `hypothesis`. Added property test suites in `tests/property/test_domain_properties.py` and `tests/property/test_feature_properties.py` validating Domain, Mathematical, Shape, Temporal, Numerical Stability, and Determinism invariants. Published `docs/TESTING_STRATEGY.md` and `docs/PERFORMANCE_HISTORY.md`.
- **ENG-06**: Refactored all 5 standard feature transformers (`FractionalDiffTransformer`, `RollingVolatilityTransformer`, `RollingZScoreTransformer`, `RSIFeatureTransformer`, `ATRFeatureTransformer`) to use 2D vectorized NumPy sliding window views (`np.lib.stride_tricks.sliding_window_view`). Achieved average calculation speedup of ~400x (pipeline total execution time dropped from 19.42s to 0.049s for 100,000 bars) with zero API breaking changes and verified numerical precision equivalence.
- **ENG-05**: Enforced mandatory explicit trade direction in `Trade` and `Order` domain models (`side: TradeSide = Field(...)`). Added negative schema validation tests asserting Pydantic `ValidationError` when `side` is omitted or invalid. Published `docs/ARCHITECTURE_INVARIANTS.md` containing core system and research integrity invariants.
- **ENG-04**: Established `pyproject.toml` as single machine-readable source of truth for runtime and dev dependencies under Major Bounded SemVer ranges (`pkg>=X.Y.Z,<(X+1).0.0`). Declared `"typer>=0.12.0,<1.0.0"` runtime dependency, updated ADR-0001, updated CI workflow (`pip install -e .[dev]`), and published institutional `docs/DEPENDENCY_POLICY.md`.
- **ENG-02**: Integrated `FEATURE_TRANSFORMER_REGISTRY` and `STRATEGY_REGISTRY` into `PipelineRunner`. `PipelineRunner.execute_experiment()` is now 100% configuration-driven and dynamically instantiates feature transformers and strategy classes from `ExperimentConfig` without hardcoded class branches.

### Fixed
- **ENG-15**: Resolved 8 critical defects in Autonomous Research Loop (`a202761` audit):
  1. Dataset ID Resolution: `CampaignDispatcherBridge` now resolves registered dataset IDs (`DS_\d{6}`) via `DatasetService.list_datasets(symbol=raw_symbol)`.
  2. Synthetic Metric Fallbacks: Removed hardcoded metrics (`1.5` Sharpe, `0.85` DSR) from research engine and completion callback; missing metrics default strictly to `0.0`.
  3. Premature Campaign Completion: Standardized campaign completion gate to check `completed_experiments >= total_experiments`.
  4. Approval Replay Protection: Enforced single-use tokens in `HumanApprovalGate` and `CampaignDispatcherBridge`.
  5. Multi-Campaign Concurrency: Director FSM remains in `SUPERVISING_EXECUTION` if other campaigns are still running.
  6. Atomic Persistence: `RehydrationSupervisor` uses `.tmp` write + `os.replace` for crash resilience.
  7. Encapsulation: `ResearchExecutionEngine` added public `update_campaign` thread-safe method.
- **ENG-03**: Removed silent `except Exception: return` block in `FeaturePipeline._verify_zero_leakage()`. Transformation errors encountered on synthetic perturbed data now raise `FeatureCalculationError`, guaranteeing that audit calculation failures strictly fail the audit rather than passing silently.
- **ENG-01**: Resolved Level 0 architecture isolation breach by moving `PipelineRunner` from `athena.core.runner` to `athena.runner` (Level 8) and purging Level 8 imports from `athena.core.__init__.py`. Restored 100% self-contained Layer 0 isolation per ADR-0002.

---

## [v0.1.0] - Foundation Release - 2026-07-31

### Added
- **Module 0 (`athena.core`)**: Primitive type definitions, exception hierarchy, component interfaces, thread-safe generic `Registry`, monadic `Result[T, E]`, `structlog` structured logging, synchronous `EventBus`, SHA-256 metadata lineage tracking, and `PipelineRunner` orchestrator.
- **Module 0.5 (`athena.models`)**: Canonical domain models (`Candle`, `Dataset`, `Order`, `Trade`, `Position`, `Feature`, `Signal`, `Hypothesis`, `Experiment`, `Metric`, `ValidationResult`, `Report`).
- **Module 1 (`athena.config`)**: Pydantic v2 YAML configuration engine (`ExperimentConfig`, `DatasetConfig`, `SimulationConfig`, etc.).
- **Module 2 (`athena.data`)**: Ingestion `DataLoader` (Parquet/CSV, date slicing, symbol filtering) and sanitization `DataCleaner` (monotonic timestamp & price anomaly validation).
- **Module 3 (`athena.features`)**: `FeatureMatrix`, base transformer abstraction, standard transformers (`FracDiff`, `Volatility`, `ZScore`, `RSI`, `ATR`), and `FeaturePipeline` with automated zero look-ahead leakage audit.
- **Module 4 (`athena.strategy`)**: `SignalDataFrame` container with strict $[-1.0, 1.0]$ weight bound validation, `AbstractStrategy`, `MeanReversionStrategy`, and `TrendFollowingStrategy`.
- **Module 5 (`athena.simulation`)**: `AbstractDragModel`, `LinearSlippageModel`, `SquareRootSlippageModel`, `SimulationResult`, and high-performance backtest `Simulator` engine.
- **Module 6 (`athena.validation`)**: `calculate_psr`, `calculate_dsr`, `StatisticalValidator` hypothesis gates, and `CombinatorialPurgedCV` with temporal purging and embargoing.
- **Module 7 (`athena.storage` & `athena.reporting`)**: `StorageRepository` (SHA-256 integrity check) and `ReportGenerator` (Markdown, JSON, and HTML tearsheets).
- **Module 8 (`athena.cli`)**: Typer CLI application (`athena run`, `athena validate-config`, `athena version`).
- **Test Suite**: Unit and statistical zero-leakage tests passing with 100% coverage across Level 0 to Level 8 modules.
- **Project Metadata & CI**: GitHub Actions CI workflow, issue templates, PR template, contribution guidelines, roadmap, citation metadata, and license.
