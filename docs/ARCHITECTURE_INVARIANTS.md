# ATHENA v2 — System Architecture & Research Integrity Invariants

**Document Version:** v1.0.0  
**Status:** Approved Engineering Invariants  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document specifies the non-negotiable **System Architecture & Research Integrity Invariants** governing **ATHENA v2**.

An invariant is a system property, rule, or contract that must hold true across all releases, refactoring tasks, and plugin extensions without exception.

---

## 2. Core Architectural Rules

1. **Strict 9-Level Layered DAG Architecture**:
   - Dependencies must flow strictly downwards from Layer 8 (Runner/CLI) to Layer 0 (Core Primitives).
   - Higher layers may import lower layers, but lower layers MUST NEVER import higher layers.
   - Level 0 (`athena.core`) must remain 100% self-contained with zero dependencies on Level 1–8 modules.

2. **Absolute Immutability Policy**:
   - All domain models (`Candle`, `Dataset`, `Order`, `Trade`, `Position`, `Feature`, `Signal`, `Hypothesis`, `Experiment`, `Metric`, `ValidationResult`, `Report`) must enforce `model_config = ConfigDict(frozen=True)`.
   - Data containers (`FeatureMatrix`, `SignalDataFrame`) wrap PyArrow tables and must not mutate in-place.

3. **Absolute Temporal Isolation**:
   - No feature transformer or strategy may access data points at $t + k$ ($k > 0$).
   - Standard data cleaning and feature engineering operations must preserve strict temporal ordering.

---

## 3. Research Integrity Invariants

1. **No Look-Ahead Bias**:
   - All feature transformations must evaluate strictly on past and present observations $t \le T$.
2. **No Future Leakage**:
   - Automated zero-leakage perturbation audits (`FeaturePipeline(audit_leakage=True)`) must run on every feature transformation.
3. **Validation Must Fail Loudly**:
   - Zero-leakage verification errors or data anomaly failures must NEVER be caught silently (`except Exception: pass` is strictly prohibited).
   - Any failure during zero-leakage calculation raises `FeatureCalculationError` or `LookAheadLeakageError` immediately.
4. **Experiments Must Be Reproducible**:
   - Every experiment execution must produce an identical SHA-256 hash when run with identical YAML configuration and seed data.
5. **Configuration Must Define Experiments**:
   - Experiments must be 100% configuration-driven via `ExperimentConfig` YAML files. No strategy class or transformer parameter may be hardcoded into `PipelineRunner`.
6. **Statistical Analysis Must Be Reproducible**:
   - Deflated Sharpe Ratio (DSR), Probabilistic Sharpe Ratio (PSR), and Combinatorial Purged Cross-Validation (CPCV) MUST use deterministic pseudo-random seeds and pre-registered trial counts ($N$).
7. **Version Information Must Be Recorded**:
   - System version (`ATHENA v2.0.0`), dataset SHA-256 checksums, and package dependencies must be embedded into stored artifact metadata (`report.json`, `report.md`).

---

## 4. Plugin System Invariants

1. **Registration via Registry**:
   - Feature transformers (`FEATURE_TRANSFORMER_REGISTRY`) and strategies (`STRATEGY_REGISTRY`) register dynamically via `@REGISTRY.register("Name")` decorators.
2. **Zero Runner Mutation**:
   - Adding a new feature transformer or quantitative alpha strategy MUST NOT require modifying `athena.runner.PipelineRunner`.

---

## 5. Exception Handling Invariants

1. **Centralized Hierarchy**:
   - Every system exception inherits from `AthenaError`.
2. **Explicit Error Scoping**:
   - Recoverable inner-loop parse errors $\rightarrow$ `Result.Err[E]`.
   - Data ingestion errors $\rightarrow$ `DataIngestionError`.
   - Feature errors $\rightarrow$ `FeatureCalculationError`.
   - Strategy errors $\rightarrow$ `StrategyExecutionError`.
   - Engine errors $\rightarrow$ `AthenaEngineError`.
3. **Context Wrapping**:
   - All caught exceptions must re-raise using `from err` chaining to preserve tracebacks.

---

## 6. Dependency Management Invariants

1. **Single Source of Truth**:
   - `pyproject.toml` is the sole machine-readable dependency specification.
2. **Major Bounded Semantic Versioning Ranges**:
   - All runtime and dev dependencies enforce `pkg>=X.Y.Z,<(X+1).0.0` bounds to prevent overnight CI breakage and numerical drift.

---

## 7. Documentation & Testing Invariants

1. **First-Class Documentation**:
   - All documentation in `/docs` must be synchronized with code changes prior to release freeze.
2. **100% Test Suite Verification**:
   - No task is marked complete without passing `pytest`, `mypy --strict src/`, and `ruff check src/ tests/` cleanly.
