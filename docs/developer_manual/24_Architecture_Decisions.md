# Chapter 24: Architectural Decision Records (ADRs)

## 1. Purpose

This chapter records the key architectural decisions (ADRs) that govern the design and implementation of ATHENA v3.

---

## 2. Architectural Decision Records Index

### ADR 001: Apache Arrow Parquet Storage over Relational SQL
- **Context**: ATHENA requires storing billions of market time-series bars with fast analytical querying and compact disk footprint.
- **Decision**: Store validated market datasets as ZSTD-compressed Apache Arrow Parquet files rather than PostgreSQL or SQLite tables.
- **Consequences**:
  - **Pros**: 3.27x disk compression ratio, zero-copy memory mapping via PyArrow, $34,800+$ rows/sec ingestion speed, portable single-file distribution.
  - **Cons**: Requires rewriting full Parquet files for updates (handled by dataset versioning).

### ADR 002: Vanilla ES Module SPA UI over React/Vue
- **Context**: The Workspace UI requires a desktop-first quantitative research interface, instant response, and zero build tool overhead.
- **Decision**: Build the UI as a Vanilla ES Module Single Page Application using standard Web APIs, Tailwind CSS runtime, and an observable state store.
- **Consequences**:
  - **Pros**: Zero node_modules dependencies, zero compilation build steps, instant browser refresh, transparent debugging.
  - **Cons**: Requires manual DOM updates in component render functions.

### ADR 003: Monadic Result Pattern for Core Execution
- **Context**: Subsystem boundaries (like Dataset Ingestion and Backtest Simulation) must fail predictably without crashing the orchestrator or swallowing error tracebacks.
- **Decision**: Wrap return values in `Result[T, E]` containers holding explicit `is_ok`, `unwrap()`, and exception context.
- **Consequences**:
  - **Pros**: Explicit error contracts, compile-time/type-checker enforced error handling.
  - **Cons**: Requires unwrapping result objects in calling functions.

### ADR 004: Combinatorial Purged Cross-Validation (CPCV) over K-Fold
- **Context**: Evaluating financial time-series strategies with standard K-Fold CV leads to catastrophic overfitting due to serial correlation and overlapping holding periods.
- **Decision**: Require CPCV with purging and embargoing as the primary statistical validation gate.
- **Consequences**:
  - **Pros**: Zero data leakage, realistic out-of-sample Sharpe estimation, reliable PBO calculation.
  - **Cons**: Higher computational cost (evaluates $\binom{N}{k}$ combinatorial paths).

---

## 3. Knowledge Check (10 Questions)

1. What storage format was chosen for market time-series in ADR 001?
2. What are the key benefits of Apache Arrow Parquet over relational SQL?
3. Why was Vanilla ES Modules chosen for the Workspace SPA UI in ADR 002?
4. What problem is solved by the Monadic `Result[T, E]` pattern in ADR 003?
5. Why was standard K-Fold cross-validation rejected in ADR 004?
6. What is the role of purging in CPCV?
7. What is the role of embargoing in CPCV?
8. How does zero-copy memory mapping improve backtest simulation speed?
9. What Pydantic configuration enforces domain model immutability?
10. How are UI component states synchronized across the SPA?

---

## 4. Practical Exercises

### Exercise 24.1: Review ADR Impact
Review `src/athena/datasets/converter.py` to see how ADR 001 (Parquet storage) is implemented in PyArrow.
