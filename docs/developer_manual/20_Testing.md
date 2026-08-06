# Chapter 20: Testing & Verification Strategy

## 1. Purpose

### Problem Solved
Quantitative software frameworks require strict verification to guarantee mathematical correctness, prevent regressions, enforce zero data leakage, and ensure static typing compliance.

ATHENA implements a multi-tier testing pipeline combining **Pytest unit tests**, **Hypothesis property-based tests**, **Zero-Leakage statistical audits**, **MyPy --strict type checks**, and **Ruff linting**.

---

## 2. Testing Pyramid & Categories

```
                  ┌───────────────────────────────┐
                  │    Property-Based Testing     │
                  │   (Hypothesis - 25 Folds)     │
                  ├───────────────────────────────┤
                  │     Zero-Leakage Audits       │
                  │ (Causality & Truncation Checks)│
                  ├───────────────────────────────┤
                  │    FastAPI & REST Integration │
                  │     (TestClient REST API)     │
                  ├───────────────────────────────┤
                  │       Unit Test Suite         │
                  │ (289 Pytest Units Across src) │
                  ├───────────────────────────────┤
                  │   Static Analysis & Typing    │
                  │ (MyPy --strict & Ruff Linter) │
                  └───────────────────────────────┘
```

---

## 3. Test Categories & Directories

1. **Unit Test Suite (`tests/unit/`)**:
   - `test_datasets_v3.py`: Dataset models, validators, fingerprinters, storage engines, registry.
   - `test_dataset_api.py`: FastAPI REST API endpoints (GET, POST import, DELETE, statistics, health).
   - `test_dataset_workspace.py`: UI static asset routes, preview slices, exploration stats.
   - `test_features.py`: RSI, ATR, Volatility, FracDiff feature transformers.
   - `test_strategy.py`: Signal generation and weight boundary bounds.
   - `test_simulation.py`: Linear drag model and backtest simulator.
   - `test_validation.py`: CPCV, Walk-Forward, DSR, PSR, PBO calculations.
   - `test_catalog.py`: Catalog CRUD, search, and Pareto frontier ranking.
   - `test_knowledge.py`: Finding extraction, Bayesian evidence accumulation, contradiction graph.
   - `test_scientist.py`: EVOI estimation, citation auditing, reasoning engine.
   - `test_director.py`: 7-State FSM, system monitor, knapsack budgeter, human gate.
   - `test_campaign.py`: DAG sorting, deduplication, checkpointing.
   - `test_workspace.py` & `test_workspace_ui.py`: FastAPI app factory, workspace routes, WebSocket ping/pong.
2. **Property-Based Tests (`tests/property/`)**:
   - Uses `hypothesis` library to generate thousands of random candle inputs and verify domain invariants (e.g., $High \ge \max(Open, Close)$).
3. **Statistical Audits (`tests/statistical/`)**:
   - Verifies zero temporal leakage in feature transformers.

---

## 4. Execution Commands

```bash
# 1. Run Complete Pytest Suite (289 Tests)
python -m pytest

# 2. Run MyPy Strict Type Checking
python -m mypy --strict src

# 3. Run Ruff Code Linter
python -m ruff check src tests scratch
```

---

## 5. Sequence Diagram: CI Pipeline Execution Flow

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Developer / Git Push
    participant CI as GitHub Actions CI
    participant Ruff as Ruff Linter
    participant MyPy as MyPy --strict
    participant Pytest as Pytest Runner

    Dev->>CI: git push origin main
    CI->>Ruff: python -m ruff check src tests scratch
    Ruff-->>CI: 0 Errors (Passed)
    CI->>MyPy: python -m mypy --strict src
    MyPy-->>CI: Success (0 Issues in 167 Files)
    CI->>Pytest: python -m pytest
    Pytest-->>CI: 289 / 289 Passed (Green)
    CI-->>Dev: Build Succeeded (CI GREEN)
```

---

## 6. Knowledge Check (10 Questions)

1. How many total pytest unit tests currently exist in ATHENA's test suite?
2. Which tool performs property-based invariant testing?
3. What command executes MyPy strict type checking?
4. Which test file verifies dataset REST API endpoints?
5. How is zero data leakage verified in feature transformers?
6. Which test file checks the 7-State FSM transitions in the Director?
7. What framework provides the `TestClient` for REST API testing?
8. What does Hypothesis test in `test_domain_properties.py`?
9. Why are static type checks mandatory before git commits?
10. Which test file verifies WebSocket connection lifecycles?

---

## 7. Practical Exercises

### Exercise 20.1: Run Quality Gate Suite
Run `python -m ruff check src tests scratch`, `python -m mypy --strict src`, and `python -m pytest` to confirm all quality gates pass 100% clean.
