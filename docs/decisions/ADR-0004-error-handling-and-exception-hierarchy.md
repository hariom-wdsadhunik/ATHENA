# ADR-0004: Structured Exception Hierarchy & Error Handling Protocol

**Status:** Accepted  
**Date:** 2026-07-31  
**Authors:** Lead Architect & Technical Writer  
**Scope:** Core Infrastructure & Error Management  

---

## Context

Robust quantitative systems require clear, predictable error handling. Swallowing exceptions, catching generic `Exception` types blindly, or returning fallbacks (like empty arrays or dummy values) leads to silent corruption of research data and unreliable simulation results.

ATHENA v2 requires a centralized, strongly typed exception hierarchy rooted in a single base exception class, ensuring that all errors propagate with full contextual diagnostics.

## Decision

1. **Root Exception Class**: We establish `AthenaError` in `athena.core.exceptions` as the root of all system exceptions.
2. **Module-Specific Exception Hierarchy**: Each subpackage derives specific exception types from `AthenaError`:

```text
AthenaError (Base Exception)
├── ConfigurationError
│   ├── ConfigNotFoundError
│   └── ConfigValidationError
├── DataError
│   ├── DataIngestionError
│   ├── SchemaMismatchError
│   └── DataCleaningError
├── FeatureError
│   ├── LookAheadLeakageError
│   └── FeatureCalculationError
├── StrategyError
│   └── StrategyExecutionError
├── SimulationError
│   └── ExecutionDragError
├── ValidationError
│   └── InsufficientDataError
├── StorageError
│   └── ArtifactChecksumError
└── ReportingError
```

3. **Error Handling Rules**:
   - **No Silent Exception Swallowing**: Bare `except:` or `except Exception: pass` is strictly prohibited.
   - **Explicit Exception Chaining**: All caught low-level exceptions (e.g., PyArrow/Pydantic errors) re-raised as ATHENA exceptions MUST use `raise AthenaSubError(...) from err`.
   - **No Dummy Fallbacks**: If data cleaning or feature extraction fails, the pipeline must raise an explicit exception rather than returning zero or null arrays.

## Consequences

### Positive
- Precise error tracing across pipeline stages.
- CLI and orchestrator engines can reliably catch and report `AthenaError` instances with structured JSON context.

### Negative / Trade-offs
- Requires defining and importing specific exception classes across all package layers.

## Compliance Verification

- Linter and code review checks enforce absence of bare `except:` blocks across all `src/` modules.

## References

- [03_Developer_Guide.md](../03_Developer_Guide.md) — Section 5 (Logging & Diagnostics)
- [07_API_Reference.md](../07_API_Reference.md) — Exception specifications per API method
