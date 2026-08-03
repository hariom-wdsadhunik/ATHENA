# ATHENA v2 — Developer & AI Engineering Guide

**Document Version:** v2.0.0  
**Status:** Approved Engineering Standard  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document establishes the mandatory software engineering standards, coding conventions, testing guidelines, Git workflows, and AI coding agent protocols for **ATHENA v2**.

All human contributors and AI coding agents MUST strictly follow the directives outlined in this guide to ensure maximum code maintainability, determinism, performance, and institutional reliability.

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [Coding Standards & Conventions](#3-coding-standards--conventions)
   * [3.1 Python Style & Modern Standards](#31-python-style--modern-standards)
   * [3.2 Type Annotations & Static Checking](#32-type-annotations--static-checking)
   * [3.3 Immutability & Defensive Design](#33-immutability--defensive-design)
4. [Naming Conventions](#4-naming-conventions)
5. [Structured Logging Guidelines](#5-structured-logging-guidelines)
6. [Testing Strategy & Quality Gates](#6-testing-strategy--quality-gates)
7. [Documentation & Docstring Standards](#7-documentation--docstring-standards)
8. [Git Workflow & PR Standards](#8-git-workflow--pr-standards)
9. [AI Coding Agent Protocol](#9-ai-coding-agent-protocol)
10. [Cross References](#10-cross-references)
11. [Revision History](#11-revision-history)
12. [Future Improvements](#12-future-improvements)

---

## 3. Coding Standards & Conventions

### 3.1 Python Style & Modern Standards
* All Python code must strictly conform to **PEP 8** standards.
* Use Python 3.11+ modern syntax features (e.g., structural pattern matching, `Self` type, `TaskGroup`).
* Maximum line length is strictly enforced at **100 characters**.
* Use explicit imports; wildcard imports (`from module import *`) are strictly prohibited.

### 3.2 Type Annotations & Static Checking
* **100% Type Annotation Coverage**: Every function, method parameter, and return value must have explicit type hints.
* All code must pass strict static type analysis using `mypy --strict` with zero warnings or errors.
* Use standard library generic types (`list[float]`, `dict[str, Any]`, `tuple[int, ...]`) rather than legacy `typing` constructs where possible.

### 3.3 Immutability & Defensive Design
* Prefer immutable data structures (`frozen=True` dataclasses, Pydantic `FrozenModel`, `pyarrow.Table`).
* Functions must be pure whenever feasible; side-effects must be contained within explicit repository or engine context handlers.
* Avoid global mutable state entirely.

---

## 4. Naming Conventions

To maintain uniformity across the quantitative codebase, adhere strictly to the following schema:

| Code Element | Convention | Example |
| :--- | :--- | :--- |
| **Modules & Packages** | Lowercase `snake_case` | `feature_engine.py`, `athena.simulation` |
| **Classes & Contracts** | Strict `PascalCase` | `DataCleaner`, `AbstractStrategy` |
| **Functions & Methods** | Lowercase `snake_case` | `compute_rolling_volatility()`, `ingest()` |
| **Variables & Fields** | Lowercase `snake_case` | `bar_timestamp`, `adjusted_close` |
| **Constants & Enums** | Uppercase `SNAKE_CASE` | `MAX_LOOKBACK_BARS`, `ExecutionType.MARKET` |
| **Private Members** | Leading single underscore | `_internal_state`, `_validate_contracts()` |
| **Type Variables** | Capital `T` or descriptive | `T_Feature`, `StrategyT` |

---

## 5. Structured Logging Guidelines

* **Framework**: Use structured JSON logging (`structlog` or standard library JSON formatter).
* **No Print Statements**: Raw `print()` statements are forbidden in library code.
* **Log Levels**:
  * `DEBUG`: Detailed numerical step diagnostics, feature calculation inner-loop states.
  * `INFO`: Pipeline milestone events (e.g., "Ingested 1,000,000 OHLCV bars", "Validation completed").
  * `WARNING`: Non-fatal anomalies (e.g., missing bar interpolated, soft memory threshold reached).
  * `ERROR`: Processing failures requiring job termination or exception handling.
* **Contextual Metadata**: Log entries must include contextual fields (`run_id`, `module`, `timestamp`).

---

## 6. Testing Strategy & Quality Gates

Every code change must pass four tiers of verification as defined in [09_QA_Handbook.md](09_QA_Handbook.md):

1. **Unit Tests**: Test individual mathematical functions, contracts, and data cleaning routines in isolation (`pytest`).
2. **Integration Tests**: Verify complete data flow between Data Loader, Feature Engine, and Simulator.
3. **Statistical Tests**: Verify zero temporal data leakage and check statistical properties of derived features.
4. **Benchmark Tests**: Ensure feature generation and simulation execution meet performance latency thresholds.

All pull requests require **100% line coverage** on core algorithmic logic and **>=95% overall repository coverage**.

---

## 7. Documentation & Docstring Standards

* **Docstring Style**: All public classes, methods, and functions must feature **Google Style Docstrings**.
* Docstrings must describe:
  1. High-level mathematical or algorithmic purpose.
  2. `Args:` with explicit descriptions and units (e.g., "volatility in annual percentage").
  3. `Returns:` with structural details.
  4. `Raises:` listing all explicit exception types.
* Markdown formatting must be used in documentation files with zero raw HTML.

---

## 8. Git Workflow & PR Standards

* **Branching Model**: Trunk-based development with short-lived feature branches:
  * Feature branches: `feat/feature-name`
  * Bug fixes: `fix/issue-description`
  * Documentation: `docs/document-name`
  * Research experiments: `research/exp-name`
* **Commit Messages**: Follow Conventional Commits specification:
  * `feat(simulation): add liquidity drag slippage model`
  * `fix(features): resolve look-ahead shift in rolling z-score`
  * `docs(api): update Strategy SDK interface contracts`
* **Pull Request Requirements**:
  * Must reference specific section of [06_Implementation_Roadmap.md](06_Implementation_Roadmap.md).
  * Must include passing CI test runs and zero static typing errors.

---

## 9. AI Coding Agent Protocol

AI Coding Agents (such as Claude Code, Antigravity, etc.) operating in this repository MUST comply with the following mandatory operational protocol:

1. **Pre-Execution Check**: Read `01_Constitution.md` and the relevant file in `/docs` before modifying code.
2. **No Unrequested Code**: Do NOT generate production logic unless explicitly requested in a documented roadmap task.
3. **Contract Enforcement**: NEVER change method signatures in `07_API_Reference.md` without an updated documentation commit.
4. **Verification Requirement**: After editing code, execute static analyzers (`mypy`, `ruff`) and test suites (`pytest`). If any test fails, analyze root cause logs before proposing modifications.
5. **No Placeholders**: AI agents must never output placeholder comments (`# TODO: implement later`) in committed code.

---

## 10. Cross References

* [01_Constitution.md](01_Constitution.md) — Governing principles and compliance rules.
* [02_Architecture.md](02_Architecture.md) — Component layout and folder structure.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Technical specifications and module contracts.
* [07_API_Reference.md](07_API_Reference.md) — Detailed interface signatures.
* [09_QA_Handbook.md](09_QA_Handbook.md) — Testing protocols and quality gates.

---

## 11. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial developer standards and AI agent protocol release for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization across all 9-level architecture modules. |
| **v2.2.0** | 2026-08-03 | Lead Architect & Technical Writer | Milestone M2 ENG-13 Documentation Synchronization for 132 passing tests & multi-OS CI matrix. |

---

## 12. Future Improvements

1. Setup automated pre-commit git hooks for static formatting (`ruff`), type checking (`mypy`), and docstring linting (`interrogate`).
2. Integrate automated AI code review checks enforcing `01_Constitution.md` compliance in CI.
