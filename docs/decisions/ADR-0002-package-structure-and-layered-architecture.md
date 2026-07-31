# ADR-0002: Package Structure & Acyclic Layered Architecture

**Status:** Accepted  
**Date:** 2026-07-31  
**Authors:** Lead Architect & Technical Writer  
**Scope:** Architecture & Module Boundaries  

---

## Context

Complex software platforms often suffer from circular imports (`ImportError`), implicit module coupling, and architectural degradation as features expand. 

ATHENA v2 requires a strictly enforced, acyclic, layered architecture where module responsibilities are cleanly isolated and dependencies flow strictly in one direction (from higher-level orchestration down to base abstractions).

## Decision

We establish a strict 9-Level Layered Architecture for the `athena` Python package (`src/athena/`).

### Layer Hierarchy & Dependency Matrix

| Layer Level | Subpackage | Allowed Imports (Must be $L < K$) | Responsibilities |
| :--- | :--- | :--- | :--- |
| **Level 0** | `athena.core` (`exceptions`, `types`, `constants`, `interfaces`, `registry`, `result`, `logging`, `events`, `metadata`) | *None (Self-Contained)* | Base exception hierarchy (`AthenaError`), type aliases, interfaces, registry, monadic Result, structured logging, event bus, and metadata. |
| **Level 0.5**| `athena.models` (`Candle`, `Dataset`, `Feature`, `Signal`, `Trade`, `Position`, `Order`, `Experiment`, `Hypothesis`, `ValidationResult`, `Metric`, `Report`) | `Level 0` | Canonical immutable Pydantic/dataclass domain models with strict validation, immutability policy, and serialization. |
| **Level 1** | `athena.config` | `Level 0, Level 0.5` | Pydantic schema validation & YAML parsing (`ExperimentConfig`). |
| **Level 2** | `athena.data` | `Level 0..1` | Ingestion loaders (`DataLoader`) and sanitization (`DataCleaner`). |
| **Level 3** | `athena.features` | `Level 0..2` | Feature pipeline (`FeaturePipeline`) and mathematical transformations. |
| **Level 4** | `athena.strategy` | `Level 0..3` | Strategy abstractions (`AbstractStrategy`) and signal generators. |
| **Level 5** | `athena.simulation` | `Level 0..4` | Backtest engine (`Simulator`), drag models (fees, slippage). |
| **Level 6** | `athena.validation` | `Level 0..5` | Statistical metrics (`StatisticalValidator`, DSR, PSR, CPCV). |
| **Level 7** | `athena.reporting`, `athena.storage` | `Level 0..6` | Parquet persistence (`StorageRepository`) & tearsheet rendering. |
| **Level 8** | `athena.core.runner`, `athena.cli` | `Level 0..7` | Top-level pipeline orchestrator (`PipelineRunner`) & CLI commands. |

```text
Level 8: [ athena.core.runner / athena.cli ]
   │
   ▼
Level 7: [ athena.reporting / athena.storage ]
   │
   ▼
Level 6: [ athena.validation ]
   │
   ▼
Level 5: [ athena.simulation ]
   │
   ▼
Level 4: [ athena.strategy ]
   │
   ▼
Level 3: [ athena.features ]
   │
   ▼
Level 2: [ athena.data ]
   │
   ▼
Level 1: [ athena.config ]
   │
   ▼
Level 0.5: [ athena.models ]
   │
   ▼
Level 0: [ athena.core (exceptions, types, constants, interfaces, registry, result, logging, events, metadata) ]
```

### Formal Proof of Zero Circular Dependencies

Let $G = (V, E)$ be the dependency graph where $V = \{L_0, L_1, \dots, L_8\}$ represents the set of subpackages, and directed edges $(L_i, L_j) \in E$ represent an import statement from $L_i$ to $L_j$.

**Rule**: An import $(L_i, L_j)$ is valid if and only if $i > j$.

**Theorem**: Graph $G$ contains zero directed cycles (is a Directed Acyclic Graph - DAG).

**Proof**:
1. Assume, for contradiction, that there exists a directed cycle $C = (v_1, v_2, \dots, v_k, v_1)$ in $G$.
2. By the import rule, for every edge $(v_m, v_{m+1})$, the layer levels satisfy $level(v_m) > level(v_{m+1})$.
3. Summing along the cycle $C$: $level(v_1) > level(v_2) > \dots > level(v_k) > level(v_1)$.
4. This implies $level(v_1) > level(v_1)$, which is a mathematical impossibility.
5. Therefore, no cycle $C$ can exist. $G$ is strictly acyclic. $\blacksquare$

## Consequences

### Positive
- Guarantee of zero circular imports at runtime.
- High testability: lower-level packages (`athena.config`, `athena.data`) can be fully tested without instantiating higher-level engines.
- Clear structural boundaries for contributors and AI coding agents.

### Negative / Trade-offs
- Higher-level utilities cannot be imported directly into lower-level modules (must use explicit dependency injection or interfaces defined at Level 0).

## Compliance Verification

- AST linting rules in CI (`import-linter` or custom AST check) will verify that no module imports from a higher layer level.

## References

- [02_Architecture.md](../02_Architecture.md) — Section 5 (Core Modules)
- [05_Technical_Requirements.md](../05_Technical_Requirements.md) — Section 5 (Module Contracts)
