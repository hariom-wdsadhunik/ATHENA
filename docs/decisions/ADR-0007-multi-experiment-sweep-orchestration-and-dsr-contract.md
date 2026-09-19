# ADR-0007: Multi-Experiment Sweep Orchestration and DSR Multiple Testing Contract

**Status:** Accepted  
**Date:** 2026-09-19  
**Scope:** Research Engine / Parameter Exploration / Statistical Integrity (ENG-11)  
**Supersedes/Clarifies:** ENG-11.1 Design Correction Pass  

---

## 1. Context

Hyperparameter exploration is an essential phase of quantitative strategy research. However, unconstrained or uncorrected multi-experiment exploration introduces two severe failure modes:
1. **Selection Bias under Multiple Testing**: As dozens or hundreds of parameter configurations are backtested, the probability of selecting an overfitted strategy purely by chance approaches 1.0 (the data snooping bias).
2. **Infrastructure Instability**: Parallel execution without strict resource bounds, or unmonitored execution loops, can exhaust system memory, cause file-write races on catalog ledgers, or waste massive compute on broken pipelines.

ATHENA requires a dedicated multi-experiment sweep orchestrator that systematically explores parameter spaces while enforcing mathematical rigor (Deflated Sharpe Ratio), determinism, sequential resource safety, and strict catalog isolation.

---

## 2. Architectural Decisions

We establish the Multi-Experiment Sweep Orchestration subsystem (`src/athena/orchestration/`) governed by the following 9 architectural decisions:

### Decision 1: Strictly Sequential Candidate Execution (`concurrency = 1`)
- **Choice**: All candidate backtests run sequentially on a single thread.
- **Rationale**: Multi-threading or multiprocessing introduces severe race conditions when appending to shared ledgers (`trials.jsonl`, `registry.json`), compounds memory pressure when holding multiple historical datasets, and obscures reproducible debugging. Sequential execution guarantees 100% deterministic backtest ordering.
- **Alternatives Considered**: `multiprocessing.Pool` or `concurrent.futures`. Rejected due to memory overhead, non-deterministic logging, and synchronization complexity.

### Decision 2: Pure Python / File-System Based Architecture
- **Choice**: Persist sweep state and trial records using JSON/YAML files and append-only `.jsonl` streams.
- **Rationale**: Introduces zero external database dependencies (e.g. SQLite, PostgreSQL, Redis). Fits naturally into ATHENA's existing file-based repository model, simplifies backup and disaster recovery, and ensures human-inspectable artifacts.
- **Alternatives Considered**: SQLite sweep database. Rejected as unnecessary dependency and schema overhead.

### Decision 3: Candidate Isolation & Catalog Auto-Registration
- **Choice**: Each trial's artifacts are stored in an isolated subdirectory: `artifacts/sweeps/<sweep_id>/trials/<trial_id>/`. Upon completion, successful trials are automatically registered into the global `ExperimentRegistry` (`artifacts/catalog/registry.json`).
- **Rationale**: Isolates trial artifacts from cluttering the root artifacts directory while maintaining unified platform-wide discovery and provenance.
- **Alternatives Considered**: Keeping sweep trials completely unregistered or in a private registry. Rejected because top candidates must be discoverable by downstream reporting and validation pipelines.

### Decision 4: In-Memory Dataset Re-use via `data_table_override`
- **Choice**: The target dataset is loaded once into memory (`DataTable`) at sweep initialization and passed via `data_table_override` to `PipelineRunner`.
- **Rationale**: Eliminates redundant disk I/O (reading and parsing Parquet tables 500+ times). Since `DataTable` is treated as strictly read-only and immutable by feature transformers and strategies, in-memory re-use is 100% safe and accelerates sweeps by orders of magnitude.
- **Alternatives Considered**: Re-reading Parquet files on every trial. Rejected due to severe I/O bottleneck.

### Decision 5: Unified Search Space Representation
- **Choice**: Reuse existing `SearchSpace` (`src/athena/optimization/builder.py`) for defining parameter bounds and generating Grid and Random candidate parameter maps.
- **Rationale**: Maximizes code reuse, maintains schema consistency across optimization and sweep modules, and ensures parameter validation is centralized.
- **Alternatives Considered**: Implementing a bespoke sweep parameter schema. Rejected to avoid redundant models.

### Decision 6: Two-Tier Execution Limits & Safety Guardrails
- **Choice**:
  - Standard Ceiling: 500 trials (applicable to all standard and autonomous loop executions).
  - Extended Ceiling: 2000 trials (requires explicit `--allow-extended-trials` flag, strictly forbidden in autonomous mode).
  - Hard Ceiling: Any configuration $>2000$ trials fails closed with `SweepGuardrailError`.
- **Rationale**: Protects against combinatorial explosions (e.g. 5 parameters with 10 values = 100,000 trials) that would freeze research servers or blow out disk quotas.

### Decision 7: Automatic Circuit Breakers for Fault Containment
- **Choice**: Halts the sweep with `SweepStatus.ABORTED` if:
  1. 5 consecutive trials fail; or
  2. After $\ge 20$ attempted trials, the failure rate exceeds 5%.
- **Rationale**: Prevents wasting hours of compute when a systematic bug (e.g., incompatible parameter, NaN division, missing column) affects the entire parameter space.

### Decision 8: Atomic State Writes and Resume Digest Verification
- **Choice**: State snapshots (`checkpoint.json`) use atomic file replacement (`.tmp` $\to$ `.json`). Resumption requires verifying that the SHA-256 hash of the input `SweepConfig` matches `sweep_config_digest`.
- **Rationale**: Guarantees zero checkpoint corruption even during abrupt power loss or SIGKILL. Digest verification prevents subtle corruption where parameters are modified between pause and resume.

### Decision 9: Mathematically Rigorous DSR Accounting Contract
- **Choice**:
  - $N_{\text{attempted}}$ (all started trials, including completed, failed, and timed-out) is passed to `trials_count` in `calculate_dsr`.
  - Sample variance of Sharpe ratios $V(\widehat{SR})$ is calculated strictly across trials with valid, finite Sharpe ratios ($N_{\text{valid\_sharpe}} \ge 2$).
  - When $N_{\text{attempted}} > 1$ but $N_{\text{valid\_sharpe}} < 2$, the engine falls back to default variance $V(\widehat{SR}) = 1.0$, sets `dsr_reliable = False`, and emits diagnostic `"INSUFFICIENT_VARIANCE_SAMPLES"`.
  - If $N_{\text{valid\_sharpe}} == 0$, `best_dsr = None`.
  - Best candidate is selected by maximum annualized Sharpe ratio among completed trials.
- **Rationale**: Guarantees that selection bias cannot be hidden by discarding failed trials or manipulating variance denominators. Adheres strictly to the statistical formulation of Bailey and López de Prado (2014).

---

## 3. Consequences

### Positive
- Systematic, reproducible hyperparameter search with automatic multiple testing correction.
- Rock-solid crash recovery with zero corrupted files.
- Memory and compute protection via rigid guardrails and circuit breakers.
- Full compatibility with existing ATHENA artifacts, registries, and reporting.

### Negative / Trade-offs
- Sequential execution takes longer than parallel sweeps on multi-core systems (a deliberate trade-off prioritizing safety, deterministic ordering, and storage integrity over speed).
- Very large parameter grids (>2000 points) cannot be evaluated in a single sweep; researchers must partition search spaces into focused sub-regions.
