# ADR-0003: Data Contracts & Temporal Isolation Protocol

**Status:** Accepted  
**Date:** 2026-07-31  
**Authors:** Lead Architect & Technical Writer  
**Scope:** Data Integrity & Research Simulation  

---

## Context

Financial quantitative research is highly vulnerable to look-ahead bias, data leakage, and non-deterministic behavior. A single unpurged rolling window or inadvertent index shift can artificially inflate backtest performance, invalidating empirical findings.

ATHENA v2 requires a binding temporal isolation protocol and data contract standard enforced across all data loaders, feature transformers, and simulation loops.

## Decision

1. **Immutable Columnar Data Contracts**: All market time-series passed between modules must be encapsulated in immutable `pyarrow.Table` objects adhering to strict structural schemas (OHLCV, Tick, Depth) defined in [05_Technical_Requirements.md](../05_Technical_Requirements.md).
2. **Strict Temporal Isolation Rule**:
   - For any time $t$, feature calculations $F(t)$ must strictly depend on data $X(\tau)$ where $\tau \le t$.
   - Positive time-shifting ($t + k$) or future window aggregations are strictly forbidden in production feature transformers.
3. **Purging & Embargoing Standard**:
   - In-Sample (IS) and Out-Of-Sample (OOS) splits must implement automatic Purging (removing overlap bars) and Embargoing (inserting temporal isolation buffers) during cross-validation.
4. **Deterministic Seed Mechanisms**:
   - All stochastic processes (Monte Carlo resampling, bootstrap iterations) must require an explicit `seed: int` parameter. Unseeded random number generators are forbidden.

## Consequences

### Positive
- Guarantees backtests reflect realistic, zero-leakage quantitative trading scenarios.
- Ensures identical inputs yield 100% identical analytical outputs across environments.

### Negative / Trade-offs
- Requires explicit temporal validation checks during feature extraction pipelines.

## Compliance Verification

- Every feature pipeline must pass the automated Zero-Leakage Audit test suite (`tests/statistical/test_zero_leakage.py`).

## References

- [01_Constitution.md](../01_Constitution.md) — Tenet II & VI
- [04_Research_Methodology.md](../04_Research_Methodology.md) — Section 5 & 6
- [09_QA_Handbook.md](../09_QA_Handbook.md) — Section 4 (Zero-Leakage Audit)
