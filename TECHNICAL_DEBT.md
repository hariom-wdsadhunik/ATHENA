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
| **ENG-08** | **Exception Naming Alignment in Documentation**<br>Standardize references in `docs/07_API_Reference.md` to use `AthenaEngineError` consistently. | Documentation | Low | **LOW** | 0.5 hours | Open |
| **ENG-09** | **CLI Execution Rich Formatting**<br>Enrich `athena.cli` execution summary outputs using `rich` terminal tables and progress indicators. | UX / CLI | Low | **LOW** | 2 hours | Open |

---

## Status Definitions

- **Open**: Identified and logged; pending implementation.
- **IN PROGRESS**: Active focus of current hardening iteration.
- **Completed**: Fixed, tested, verified, documented, and committed.
- **Deferred**: Postponed to a future release phase.
