# ATHENA v2 — Technical Debt & Audit Registry

This registry tracks all technical debt, architectural deviations, code quality findings, and refactoring items identified during the Phase 2 Engineering Audit of ATHENA v2 (`D:\Athena`).

---

## Technical Debt Log

| ID | Title / Description | Category | Risk Level | Priority | Est. Effort | Current Status |
|:---:|---|:---:|:---:|:---:|:---:|:---:|
| **ENG-00** | **Baseline Architecture Freeze**<br>Document v0.1.0 baseline architecture, create technical debt registry, and establish decision log. | Architecture / Governance | Low | **CRITICAL** | 1 hour | **Completed** |
| **ENG-01** | **`athena.core` Layer 0 Isolation Breach**<br>Move `runner.py` from `src/athena/core/runner.py` to `src/athena/runner.py` (Level 8) and remove `PipelineRunner` export from `athena.core.__init__.py`. | Architecture / Layering | High | **CRITICAL** | 2 hours | **Completed** |
| **ENG-02** | **Hardcoded Component Execution in `PipelineRunner`**<br>Refactor `PipelineRunner` to dynamically resolve feature transformers and strategy classes from `ExperimentConfig` using `Registry`. | Maintainability / Config | High | **CRITICAL** | 3 hours | **Completed** |
| **ENG-03** | **Silent Exception Catch in Zero-Leakage Audit**<br>Remove `except Exception: pass` block in `FeaturePipeline._verify_zero_leakage()` and log/raise context-wrapped errors. | Research Integrity / Safety | High | **HIGH** | 1 hour | **Completed** |
| **ENG-04** | **Dependency Specification Alignment**<br>Synchronize `pyproject.toml` minimum version bounds (`pyarrow>=15.0.0`, `numpy>=1.26.0`, `pydantic>=2.7.0`) with ADR-0001 specifications. | Dependency / Compliance | Medium | **HIGH** | 0.5 hours | **Completed** |
| **ENG-05** | **Remove Default `TradeSide.BUY` from `Trade` Model**<br>Remove default value for `side` in `Trade` model schema to enforce explicit execution side declaration. | Public API / Models | Low | **MEDIUM** | 0.5 hours | **Completed** |
| **ENG-06** | **Vectorized Feature Calculation Optimization**<br>Refactor feature transformers (`FractionalDiff`, `RollingZScore`, `RollingVolatility`, `RSI`, `ATR`) to use vectorized numpy sliding window operations instead of scalar `for` loops. | Performance | Medium | **MEDIUM** | 4 hours | **Completed** |
| **ENG-07** | **Property-Based Testing Integration**<br>Add `hypothesis` property-based tests for domain models (`Candle`, `SignalDataFrame`) and feature transformers under stochastic inputs. | Testing Quality | Medium | **MEDIUM** | 3 hours | **Completed** |
| **ENG-08** | **Walk Forward Validation Engine**<br>Implement reusable `WalkForwardValidator` in `athena.validation` supporting rolling, anchored, and expanding window modes with zero temporal leakage. | Research Engine | High | **CRITICAL** | 4 hours | **Completed** |
| **ENG-09** | **Full CPCV Integration into PipelineRunner**<br>Refactor `CombinatorialPurgedCV` into `CPCVSplitter`, `CPCVPathReconstructor`, and `CPCVValidator` with `VALIDATOR_REGISTRY` integration into `PipelineRunner`. | Research Engine | High | **CRITICAL** | 3 hours | **Completed** |
| **ENG-10** | **Monte Carlo Validation Engine**<br>Implement trade shuffling and block bootstrap return resampling engines for statistical confidence interval estimation. | Research Engine | High | **HIGH** | 4 hours | **Completed** |
| **ENG-11** | **Experiment Orchestrator**<br>Implement multi-experiment grid/random hyperparameter search orchestrator with DSR multiple testing correction. | Research Engine | High | **HIGH** | 5 hours | Open |
| **ENG-12** | **Research Report Enhancements**<br>Enrich Markdown and HTML research tearsheets with Walk Forward, CPCV, and Monte Carlo diagnostic charts. | Reporting | Medium | **MEDIUM** | 3 hours | Open |
| **ENG-13** | **Documentation Synchronization**<br>Synchronize public API references and technical documentation with completed research engine implementations. | Documentation | Low | **LOW** | 1 hour | Open |
| **ENG-14** | **Campaign Manager Control Center (v3 Sprint 2 Part 5)**<br>Implement Campaign models, execution engine lifecycle, FastAPI workspace REST endpoints, dashboard metrics, and test isolation. | Research Workspace | High | **CRITICAL** | 6 hours | **Completed** |
| **ENG-15** | **Autonomous Research Loop Regression Audit & Hardening (v3 Task 3)**<br>Fixed dataset ID resolution, eliminated synthetic metric fallbacks, enforced campaign completion rules, fixed approval replay protection, handled Director concurrency, enforced atomic persistence, added thread-safe engine API. | Research Engine / Autonomous Loop | High | **CRITICAL** | 4 hours | **Completed** |
| **ENG-16** | **Post-Hardening Metric Integrity & Availability Semantics (v3 Task 3 Post-Hardening)**<br>Eliminated semantic ambiguity between calculated 0.0 metrics and unavailable/uncalculated metrics. Updated Campaign models, research execution engine, completion callback, and workspace REST endpoints to preserve float \| None semantics. | Research Engine / Scientific Integrity | High | **CRITICAL** | 2 hours | **Completed** |
| **ENG-17** | **Interactive Knowledge Graph Visualizer & Provenance Engine (v3 Task 20 Phase 2)**<br>Implemented zero-dependency interactive SVG Knowledge Graph Visualizer (`graph.js`) with Pydantic serialization contract alignment, multi-tier layout, contradiction mode, node inspector, search, filters, and unit/REST integration test suite. | Research Workspace / Knowledge Engine | High | **CRITICAL** | 5 hours | **Completed** |
| **ENG-18** | **Optional LLM Scientist Architecture Audit (v3 Task 21 Phase 1)**<br>Audited AI Scientist subsystem, defined `AbstractLLMProvider` interface, `EvidenceBundle` grounding contract, `CitationValidator` post-LLM validation gate, deterministic fallback mechanism, 12 scientific integrity invariants, and 10-phase roadmap. | AI Scientist / Research Engine | High | **CRITICAL** | 4 hours | **Completed** |
| **ENG-19** | **Optional LLM Scientist Provider Contract & Foundation (v3 Task 21.1)**<br>Implemented provider-neutral abstraction layer (`AbstractLLMProvider`, `LLMProviderRequest`, `LLMProviderResponse`, `LLMErrorCategory`, `LLMOperationalMetadata`). Enforced zero third-party SDK dependencies, strict isolation between operational telemetry and backtest metrics, and 9 explicit error status categories with 355 passing pytest suite. | AI Scientist / LLM Integration | High | **CRITICAL** | 3 hours | **Completed** |
| **ENG-20** | **Evidence Grounding & EvidenceBundle Serialization Engine (v3 Task 21.2)**<br>Implemented immutable `EvidenceBundle` and `EvidenceBundleBuilder` (`src/athena/scientist/evidence/`). Establishes bounded, deterministic, grounded prompt context serialization from ATHENA research artifacts (experiments, findings, contradictions, datasets, strategy/feature registries) with strict `float \| None` metric preservation, explicit truncation, citation IDs, and 363 passing pytest suite. | AI Scientist / Grounding | High | **CRITICAL** | 4 hours | **Completed** |
| **ENG-21** | **Structured Scientist LLM Response Contract (v3 Task 21.3)**<br>Implemented `ScientistLLMResponse` and typed sub-models (`src/athena/scientist/llm/response.py`). Establishes structured reasoning output contract with explicit claim classification (`ScientistClaim`), metric claims (`MetricClaim`), qualitative model uncertainty (`ModelUncertainty`), explicit citations, strategy/feature references, proposed experiments (`ProposedLLMExperiment`), and 372 passing pytest suite. | AI Scientist / Response Contract | High | **CRITICAL** | 3 hours | **Completed** |

---

## Status Definitions

- **Open**: Identified and logged; pending implementation.
- **IN PROGRESS**: Active focus of current hardening iteration.
- **Completed**: Fixed, tested, verified, documented, and committed.
- **Deferred**: Postponed to a future release phase.
