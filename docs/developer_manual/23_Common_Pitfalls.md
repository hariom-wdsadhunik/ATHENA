# Chapter 23: Common Engineering Pitfalls & Sharp Edges

## 1. Purpose

This chapter documents critical pitfalls, anti-patterns, and engineering mistakes that senior engineers must avoid when working on ATHENA.

---

## 2. Top 10 Anti-Patterns to Avoid

### 1. Data Leakage via Global Normalization
- **Pitfall**: Computing mean/std across the full time-series before splitting into cross-validation folds.
- **Consequence**: Test data leaks into training data, producing unrealistically high Sharpe ratios.
- **Rule**: Compute normalization statistics strictly within each training fold window.

### 2. Ignoring Overlapping Holding Periods in Cross-Validation
- **Pitfall**: Using standard K-Fold CV on time-series with multi-day holding periods.
- **Consequence**: Highly correlated adjacent samples leak performance information between train and test sets.
- **Rule**: Always use Combinatorial Purged Cross-Validation (CPCV) with purging and embargoing.

### 3. Modifying Raw CSV Files
- **Pitfall**: In-place editing of raw source files in `datasets/raw/`.
- **Consequence**: Breaks cryptographic SHA-256 fingerprint reproducibility.
- **Rule**: Raw CSV files are immutable. All operations produce versioned Parquet tables.

### 4. Non-Deterministic Random Seeds
- **Pitfall**: Omitting explicit random seeds in Monte Carlo resampling or hyperparameter optimization.
- **Consequence**: Backtest results change on every execution run.
- **Rule**: Always pass explicit `seed: int = 42` parameters.

### 5. Mutating Pydantic Domain Models
- **Pitfall**: Attempting to assign attributes to domain models (`model.attribute = new_val`).
- **Consequence**: Raises Pydantic immutability error (`ValidationError: Model is frozen`).
- **Rule**: Treat domain models as value objects. Use `.model_copy(update={...})` to construct updated copies.

### 6. Main Looper Blocking Calls
- **Pitfall**: Executing long-running synchronous I/O or backtest loops directly inside FastAPI async route handlers.
- **Consequence**: Blocks the FastAPI event loop, freezing all REST and WebSocket connections.
- **Rule**: Offload heavy computational tasks to thread/process pools or background workers.

### 7. Soft Assertions & Symptom Masking
- **Pitfall**: Wrapping failing core calculations in try/except blocks that swallow errors and return dummy zero-filled arrays.
- **Consequence**: Masks underlying bugs and produces misleading backtest curves.
- **Rule**: Fail fast using explicit `AthenaError` exceptions.

### 8. Hardcoded Windows Paths
- **Pitfall**: Using hardcoded string paths with backslashes (`"datasets\\raw\\file.csv"`).
- **Consequence**: Fails on Linux/macOS CI runners.
- **Rule**: Always use `Path` objects from Python `pathlib`.

### 9. Omitting MyPy Type Annotations
- **Pitfall**: Defining functions without explicit parameter and return type annotations.
- **Consequence**: Fails `mypy --strict src` quality gate.
- **Rule**: Annotate every function parameter and return type explicitly.

### 10. Bypassing Human Approval Gates
- **Pitfall**: Programmatically auto-approving high-risk campaign actions without human token validation.
- **Consequence**: Violates the Zero Live Trading Invariant safety rules.
- **Rule**: Require explicit human sign-off tokens for high-risk campaign execution.

---

## 3. Knowledge Check (10 Questions)

1. Why is global z-score normalization over a full dataset considered data leakage?
2. What happens when attempting to mutate a Pydantic model with `frozen=True`?
3. How does purging resolve temporal correlation leakage in cross-validation?
4. Why are hardcoded backslash paths prohibited in ATHENA?
5. What is the consequence of blocking the FastAPI main event loop?
6. Why are raw CSV files treated as immutable?
7. What tool catches untyped function arguments during CI builds?
8. How should updated domain models be constructed from frozen Pydantic instances?
9. What parameter ensures deterministic execution in Monte Carlo simulation?
10. What is the ATHENA policy on swallowing exceptions with fallback dummy values?

---

## 4. Practical Exercises

### Exercise 23.1: Identify Anti-Patterns
Review `scratch/` test scripts and verify that no hardcoded paths, non-deterministic seeds, or unpurged CV splits exist.
