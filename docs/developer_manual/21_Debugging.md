# Chapter 21: Debugging & Troubleshooting Guide

## 1. Purpose

### Problem Solved
When a quantitative experiment fails, a REST endpoint returns an HTTP 500, or dataset validation drops a health score, developers need systematic procedures to diagnose and resolve root causes rapidly.

This guide provides diagnostic workflows, log inspection paths, common error tracebacks, and resolution steps for every ATHENA subsystem.

---

## 2. Diagnostic Tools & Locations

- **System Logs**: Background task outputs logged to `.system_generated/tasks/task-XXXX.log`.
- **Dataset Registry Index**: `datasets/registry/registry.json`.
- **Validation JSON Audits**: `datasets/validation/DS_XXXXXX.json`.
- **Experiment Catalog**: `artifacts/catalog/registry.json`.
- **Pytest Traceback Detail**: `python -m pytest -vv --tb=short`.

---

## 3. Common Error Scenarios & Solutions

### Scenario 1: `DatasetError: OHLC Logic Violation`
- **Symptom**: `DatasetValidator` assigns low health score or throws validation error.
- **Root Cause**: High price $< \max(Open, Close)$ or Low price $> \min(Open, Close)$ in source CSV export.
- **Diagnostic Command**: Inspect `datasets/validation/DS_XXXXXX.json` for `"invalid_ohlc"` count.
- **Fix**: Re-export raw CSV from broker using clean M5/H1 bar data or run validator repair.

### Scenario 2: `ArrowTypeError: object of type <class 'str'> cannot be converted to int`
- **Symptom**: PyArrow fails during array creation from string ISO timestamps.
- **Root Cause**: Passing raw ISO strings directly into `pa.array(..., type=pa.timestamp("ns", tz="UTC"))`.
- **Fix**: Parse timestamps into Python `datetime(..., tzinfo=UTC)` objects before creating PyArrow array:
  `pa.array([datetime(2026, 1, 1, 10, 0, tzinfo=UTC)], type=pa.timestamp("ns", tz="UTC"))`.

### Scenario 3: `HTTP 500: Unexpected error during dataset import`
- **Symptom**: REST API `POST /api/v1/datasets/import` returns 500 error.
- **Root Cause**: Temporary upload filename contains invalid characters (e.g. colon `:` or backslashes `\`) on Windows OS.
- **Fix**: Use `uuid4().hex` for generating unique temporary filenames (`upload_uuid.csv`).

### Scenario 4: `StrategyExecutionError: Signal weights exceed [-1.0, +1.0]`
- **Symptom**: Backtest simulator fails during signal validation.
- **Root Cause**: Strategy generated allocation weights $> 1.0$ or $< -1.0$.
- **Fix**: Enforce `np.clip(weights, -1.0, 1.0)` inside strategy signal generator.

---

## 4. Sequence Diagram: Diagnostic Investigation Workflow

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Senior Engineer
    participant Pytest as Pytest / CLI
    participant Log as Log File (.system_generated/)
    participant Val as Validation JSON (datasets/validation/)

    Dev->>Pytest: python -m pytest tests/unit/test_dataset_api.py
    Pytest-->>Dev: FAIL: AssertionError (500 == 201)
    Dev->>Log: View task log (.system_generated/tasks/task-XXXX.log)
    Log-->>Dev: Traceback: Invalid path syntax on tempfile write
    Dev->>Val: Inspect validation output JSON
    Dev->>Dev: Apply fix using uuid4().hex for temp filenames
    Dev->>Pytest: Re-run Pytest
    Pytest-->>Dev: PASS (9/9 Passed)
```

---

## 5. Knowledge Check (10 Questions)

1. Where are background task execution logs stored?
2. What diagnostic JSON file contains data quality error counts for dataset `DS_000001`?
3. How do you fix an `ArrowTypeError` when converting string ISO timestamps to PyArrow arrays?
4. What parameter option makes pytest show detailed short tracebacks?
5. How can you inspect the current state of the Experiment Catalog on disk?
6. What error is raised when strategy target weights exceed $[-1.0, +1.0]$?
7. What tool checks for static typing errors before committing code?
8. Why can `tempfile.mktemp()` fail on Windows operating systems?
9. Where are persistent dataset registry IDs stored?
10. How do you verify that zero data leakage occurred during feature engineering?

---

## 6. Practical Exercises

### Exercise 21.1: Debug a Mock Dataset Failure
Modify a test timestamp string in `tests/unit/test_datasets_v3.py` to trigger an `ArrowTypeError`, inspect the failure traceback, and fix it using `datetime(..., tzinfo=UTC)`.
