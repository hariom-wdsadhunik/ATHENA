# ATHENA v2 — Quality Assurance & Testing Handbook

**Document Version:** v2.0.0  
**Status:** Approved Quality Standard  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document specifies the complete Quality Assurance (QA) framework, testing protocols, benchmarking standards, release verification procedures, and reproducibility requirements for **ATHENA v2**.

The QA framework guarantees that every release of ATHENA v2 is mathematically accurate, temporally isolated, deterministically reproducible, and free of performance or statistical regressions.

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [Testing Strategy Hierarchy](#3-testing-strategy-hierarchy)
4. [Validation & Zero-Leakage Audit Procedures](#4-validation--zero-leakage-audit-procedures)
5. [Regression Testing & Statistical Drift Suite](#5-regression-testing--statistical-drift-suite)
6. [Performance Benchmarking & Profiling](#6-performance-benchmarking--profiling)
7. [Environment Reproducibility Requirements](#7-environment-reproducibility-requirements)
8. [Pre-Release Quality Verification Checklist](#8-pre-release-quality-verification-checklist)
9. [Cross References](#9-cross-references)
10. [Revision History](#10-revision-history)
11. [Future Improvements](#11-future-improvements)

---

## 3. Testing Strategy Hierarchy

Testing in ATHENA v2 is structured across four rigorous tiers:

```text
+-------------------------------------------------------------+
| TIER 4: BENCHMARK & MEMORY AUDIT TESTS                      |
| (Execution Speed, Memory Limits, Multi-core Scaling)        |
+-------------------------------------------------------------+
| TIER 3: STATISTICAL & ZERO-LEAKAGE TESTS                    |
| (DSR/PSR Calculations, Temporal Purging, Forward Shift Audit|
+-------------------------------------------------------------+
| TIER 2: INTEGRATION & PIPELINE TESTS                        |
| (Data Loader -> Feature Engine -> Simulator -> Validation)  |
+-------------------------------------------------------------+
| TIER 1: UNIT & CONTRACT TESTS                               |
| (Pure Functions, Schema Validators, Math Invariants)       |
+-------------------------------------------------------------+
```

### 3.1 Tier 1: Unit & Contract Tests
* **Scope**: Micro-level testing of isolated functions, mathematical formulas, Pydantic configuration schemas, and data cleaner imputations.
* **Coverage Gate**: 100% line and branch coverage on core mathematical modules (`athena.features`, `athena.validation`).
* **Tooling**: `pytest`, `pytest-cov`, `hypothesis` (property-based testing).

### 3.2 Tier 2: Integration & Pipeline Tests
* **Scope**: End-to-end verification of data flow between Data Layer, Feature Engine, Strategy SDK, Simulator, and Reporting modules.
* **Validation**: Ensures contracts defined in [07_API_Reference.md](07_API_Reference.md) pass data without structural type conversions or silent mutations.

### 3.3 Tier 3: Statistical & Zero-Leakage Tests
* **Scope**: Verification of statistical significance calculations and automated temporal shift audit.
* **Leakage Test Protocol**: Inserts synthetic future spikes at $t + k$ and verifies that feature vectors at $t$ remain 100% invariant (zero correlation).

### 3.4 Tier 4: Benchmark & Memory Audit Tests
* **Scope**: Evaluates processing throughput and memory allocation limits under full-scale datasets (1,000,000+ rows).

---

## 4. Validation & Zero-Leakage Audit Procedures

Every build MUST pass the automated Zero-Leakage Audit procedure (`pytest tests/statistical/test_zero_leakage.py`):

```text
[ Raw Data Series X(t) ] ───────> [ Compute Feature F(t) ]
                                             │
                                             ▼
[ Perturbed Data X'(t) ] ───────> [ Re-compute Feature F'(t) ]
(Inject Spikes at t > T)                     │
                                             ▼
                                  [ Assert F(t) == F'(t) ]
                                 (Must be 100% Identical)
```

If $F(t) \neq F'(t)$ for any $t \le T$, the test fails immediately, blocking CI merge due to temporal look-ahead leakage.

---

## 5. Regression Testing & Statistical Drift Suite

To prevent subtle analytical or numerical regressions during code refactoring:

1. **Golden Artifact Regression**: A suite of 10 standard synthetic benchmark datasets is stored in `tests/data/golden/`.
2. **Numerical Sensitivity Test**: Re-computed metrics (Sharpe Ratio, Max Drawdown, DSR, PSR) must match golden reference values to within $\epsilon = 10^{-12}$ relative precision.
3. **Statistical Integrity Check**: Ensures statistical distribution estimators (skewness, kurtosis, p-value adjustments) do not drift across library dependency updates (e.g., NumPy or SciPy upgrades).

---

## 6. Performance Benchmarking & Profiling

### 6.1 Performance Benchmarks

| Component | Target Metric | SLA / Threshold |
| :--- | :--- | :--- |
| **Data Loader** | 1,000,000 OHLCV rows ingestion | $< 1.0$ second |
| **Feature Engine** | 50 features $\times$ 1,000,000 rows | $< 2.0$ seconds |
| **Vector Simulator** | 1,000,000 bars backtest pass | $< 500$ milliseconds |
| **Memory Ceiling** | Peak memory usage ratio | $\le 2.0 \times$ Raw Dataset Size |
| **Parallel Scaling**| Multi-core scaling efficiency | $\ge 85\%$ up to 16 cores |

### 6.2 Profiling Tools
* Memory Profiling: `memray` for tracking C-extension and Python heap allocations.
* CPU Profiling: `cProfile` and `py-spy` for identifying inner-loop bottlenecks.

---

## 7. Environment Reproducibility Requirements

To guarantee 100% deterministic reproducibility across different operating systems and hardware:

1. **Dependency Locking**: All environment dependencies MUST be locked via `pyproject.toml` and pinned lock files (`uv.lock` or `poetry.lock`).
2. **Explicit Seed Injection**: All stochastic modules (Monte Carlo simulation, cross-validation splitters) MUST accept explicit, loggable integer seeds.
3. **Floating-Point Determinism**: Floating-point operations must set environment flags:
   * `PYTHONHASHSEED=0`
   * Single-threaded BLAS/LAPACK execution during validation benchmarks (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`).

---

## 8. Pre-Release Quality Verification Checklist

Before tagging any production release (e.g., `v2.0.0`), the Release Engineer must sign off on the following checklist:

| Verification Item | Command / Protocol | Pass Criteria | Status |
| :--- | :--- | :--- | :--- |
| **Constitutional Audit** | Manual & CI Dependency Check | Zero trading/broker dependencies present. | **PASS** |
| **Static Type Check** | `python -m mypy --strict src` | 0 Errors across 59 source files | **PASS** |
| **Code Linting** | `python -m ruff check src tests` | 0 Warnings | **PASS** |
| **Unit & Integration** | `python -m pytest` | 131 Tests Pass, 100% Core Coverage | **PASS** |
| **Zero-Leakage Audit** | `python -m pytest tests/unit/test_features.py` | 100% Temporal Isolation Invariants Pass | **PASS** |
| **Property Invariants** | `python -m pytest tests/property/` | Hypothesis Property Tests Pass | **PASS** |
| **Performance SLA** | `python scratch/benchmark_optimization.py` | SLA Thresholds Met (Grid & Random) | **PASS** |
| **GitHub Actions CI** | Multi-OS Matrix (Windows/Ubuntu, Py3.11/3.12) | 100% Green CI Status | **PASS** |

---

## 9. Cross References

* [01_Constitution.md](01_Constitution.md) — Tenets governing determinism and reproducibility.
* [03_Developer_Guide.md](03_Developer_Guide.md) — Coding and testing standards.
* [04_Research_Methodology.md](04_Research_Methodology.md) — Statistical testing methodology verified by QA.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Non-functional SLA thresholds.
* [06_Implementation_Roadmap.md](06_Implementation_Roadmap.md) — Milestone quality gates.
* [07_API_Reference.md](07_API_Reference.md) — Component interface contracts tested by QA.

---

## 10. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial release of QA handbook and release verification protocol for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization for 113 passing tests & multi-OS CI matrix. |
| **v2.2.0** | 2026-08-03 | Lead Architect & Technical Writer | Milestone M3 ENG-14 Hyperparameter Optimization Engine for 131 passing tests. |

---

## 11. Future Improvements

1. Setup automated benchmark tracking dashboard integrated into GitHub Actions CI.
2. Implement automated mutation testing (`mutmut`) to evaluate test suite robustness.
