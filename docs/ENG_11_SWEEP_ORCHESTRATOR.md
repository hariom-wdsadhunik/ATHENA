# ATHENA Multi-Experiment Sweep Orchestrator (ENG-11)

## 1. Overview & Purpose

The **Multi-Experiment Sweep Orchestrator** (`athena.orchestration`) provides a systematic, reproducible, and safe framework for hyperparameter exploration in quantitative trading strategies. It enables running grid and random parameter sweeps across defined search spaces while preserving ATHENA's core scientific invariants:

1. **Strict Temporal and Data Isolation**: Datasets are treated as immutable inputs.
2. **Deflated Sharpe Ratio (DSR) Multiple Testing Correction**: Accounting for selection bias across all attempted candidates.
3. **Deterministic Sequential Execution**: Zero race conditions, consistent backtest ordering.
4. **Resilient Checkpointing**: Atomic checkpointing and append-only ledger streams enabling resumption after interruption.
5. **Fail-Closed Circuit Breakers**: Automatic containment of systematic errors.

---

## 2. Architecture & Design

The orchestrator operates as a Level 8 subsystem within ATHENA's layered architecture, consuming existing components:
- `athena.core.config.ExperimentConfig`
- `athena.optimization.builder.SearchSpace`
- `athena.runner.PipelineRunner`
- `athena.catalog.registry.ExperimentRegistry`
- `athena.validation.statistical.calculate_dsr`

```
┌────────────────────────────────────────────────────────────────────────┐
│                        SweepConfig (YAML / CLI)                        │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      MultiExperimentOrchestrator                       │
│                                                                        │
│  1. Pre-load Dataset once ────────► Cache DataTable in-memory          │
│  2. Expand SearchSpace ───────────► Grid / Random candidate list       │
│  3. Checkpoint Manager ───────────► Load / Resume state & trials.jsonl │
│  4. Sequential Loop (concurrency=1)                                    │
│     ├─ Deep-copy Base Config & inject candidate params                 │
│     ├─ Set output_dir to artifacts/sweeps/<sweep_id>/trials/<trial_id> │
│     ├─ Execute PipelineRunner(data_table_override=table)               │
│     ├─ Record TrialResult (COMPLETED / FAILED / TIMEOUT)              │
│     ├─ Update trials.jsonl & atomic checkpoint.json                    │
│     └─ Evaluate Circuit Breaker (consecutive & rate thresholds)        │
│  5. Statistical Aggregation                                            │
│     ├─ Extract valid Sharpe ratios from completed trials               │
│     ├─ Calculate sample variance V(SR) across candidates               │
│     ├─ Select Best Candidate (max Sharpe)                              │
│     └─ Compute DSR using N_attempted and V(SR)                         │
│  6. Auto-register successful trials into ExperimentRegistry            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Search Strategies & Reproducibility

### Grid Search
- Computes the Cartesian product of all discretized parameter values defined in `SearchSpace`.
- The evaluation order is strictly deterministic, sorted by parameter keys and values.
- Total trials $N = \prod_{p} |V_p|$. If $N$ exceeds guardrail limits, sweep generation fails closed before execution starts.

### Random Search
- Uniformly samples parameter combinations from continuous or discrete parameter bounds.
- Driven by an explicit, mandatory integer seed (`random_seed`).
- Two runs with the identical `random_seed` and `n_random_trials` generate identical sequences of candidate configurations.

---

## 4. DSR Scientific Accounting Contract

When multiple strategy parameter variations are tested against the same historical dataset, the maximum observed Sharpe ratio is positively biased due to data mining / selection bias. ATHENA uses Marcos López de Prado's **Deflated Sharpe Ratio (DSR)** to calculate the probability that the best observed Sharpe ratio exceeds what would be expected by random chance under multiple testing.

### Mathematical Invariants

1. **Attempt Accounting ($N_{\text{attempted}}$)**:
   - `trials_count` passed to `calculate_dsr` is strictly the number of all attempted trials ($N_{\text{attempted}} = N_{\text{completed}} + N_{\text{failed}} + N_{\text{timed\_out}}$), NOT merely completed or filtered trials.
   - Truncating failed trials from `trials_count` would falsely understate search intensity and inflate reported DSR.

2. **Variance Calculation ($V(\widehat{SR})$)**:
   - The variance of trial Sharpe ratios $V(\widehat{SR})$ is calculated using the sample variance (`ddof=1`) strictly across trials that completed and yielded a finite, valid Sharpe ratio ($N_{\text{valid\_sharpe}} \ge 2$).
   - Failed or degenerate backtests (e.g. 0 trades, NaN returns) are excluded from the Sharpe distribution calculation because they have no meaningful Sharpe ratio.

3. **Insufficient Variance Fallback**:
   - If $N_{\text{attempted}} > 1$ but $N_{\text{valid\_sharpe}} < 2$, variance cannot be empirically estimated from the sample.
   - The engine falls back to default variance $V(\widehat{SR}) = 1.0$, sets `dsr_reliable = False`, and sets `dsr_diagnostic = "INSUFFICIENT_VARIANCE_SAMPLES"`.
   - If $N_{\text{valid\_sharpe}} == 0$, no valid candidate exists: `best_dsr = None`.

4. **Return Series Extraction**:
   - The skewness ($\gamma_3$) and kurtosis ($\gamma_4$) fed to `calculate_dsr` are calculated directly from the realized daily/bar return series of the best-performing candidate backtest.

---

## 5. Execution Limits & Safety Guardrails

To prevent unbounded compute consumption, accidental infinite sweeps, or combinatorial explosions, the orchestrator enforces rigid two-tier ceilings:

| Parameter | Standard / Autonomous | Extended (Human-Approved) |
|---|---|---|
| **Trial Ceiling** | 500 trials | 2000 trials |
| **CLI Flag Required** | None | `--allow-extended-trials` |
| **Autonomous Loop Override** | Forbidden | Forbidden |
| **Absolute Maximum Ceiling** | 2000 trials | 2000 trials (Hard Error) |

If an autonomous agent or non-interactive script attempts to specify $>500$ trials, or if any caller specifies $>2000$ trials, `SweepGuardrailError` is raised immediately during configuration validation.

---

## 6. Circuit Breakers & Fault Isolation

Sweeps are protected by automated circuit breakers that halt execution before compute resources are wasted on systematically broken configurations:

1. **Consecutive Failure Breaker**:
   - If **5 consecutive trials** fail, the sweep transitions immediately to `ABORTED`.
2. **Failure Rate Breaker**:
   - After at least **20 attempted trials**, if the overall failure rate exceeds **5%**, the sweep transitions immediately to `ABORTED`.
3. **Per-Trial Fault Isolation**:
   - Exceptions inside a candidate's backtest pipeline are caught, logged, and recorded as `TrialStatus.FAILED` with the full traceback stored in `trials.jsonl`.
   - An individual candidate failure does not crash the orchestrator.

---

## 7. Checkpointing & Resume Semantics

### Storage Layout
```
artifacts/sweeps/<sweep_id>/
├── checkpoint.json           # Atomic JSON state snapshot
├── trials.jsonl              # Append-only journal of trial records
├── sweep_config.yaml         # Original sweep specification
├── sweep_summary.json        # Final sweep results & DSR metrics
└── trials/                   # Isolated candidate artifacts
    ├── trial_0000/
    │   ├── experiment_config.json
    │   ├── metrics.json
    │   └── tearsheet.html
    └── trial_0001/
        ...
```

### Atomic State Writes
- `checkpoint.json` is written via a temporary file (`checkpoint.json.tmp`) and atomically renamed (`os.replace`).
- `trials.jsonl` is an append-only, immediately flushed log of every completed/failed trial.

### Resuming Interrupted Sweeps
- A sweep can be resumed using `--resume` pointing to an existing `sweep_id` directory.
- **Config Digest Verification**: The resume routine verifies that the SHA-256 digest of the provided `SweepConfig` matches the `sweep_config_digest` stored in `checkpoint.json`. Any divergence in parameters, dataset, or strategy raises `SweepResumeError`.
- Already completed trials are identified by `trial_index` and skipped. Execution resumes sequentially from the first unexecuted candidate.

---

## 8. CLI Reference

### Running a Sweep
```bash
# Grid sweep
python -m athena.cli sweep --config configs/sweeps/sma_grid.yaml

# Random sweep with extended trial approval
python -m athena.cli sweep --config configs/sweeps/ema_random.yaml --allow-extended-trials

# Resuming an interrupted sweep
python -m athena.cli sweep --config configs/sweeps/sma_grid.yaml --resume
```

### Sample `SweepConfig` YAML
```yaml
sweep_id: sweep_eurusd_sma_crossover
search_type: grid
random_seed: 42
max_trials: 50
timeout_per_trial_seconds: 300.0

base_experiment_config_path: configs/experiments/base_sma.json

search_space:
  strategy:
    fast_period: [5, 10, 15, 20]
    slow_period: [30, 45, 60, 90]
```

---

## 9. Statistical Limitations & Epistemological Guidance

1. **Parameter Correlation**: Grid and random sweeps evaluate points across parameter space without modeling parameter covariance or non-linear interactions during generation.
2. **DSR Interpretation**: A high DSR indicates that the best candidate's Sharpe ratio is unlikely to be an artifact of testing $N$ independent strategies. However, DSR assumes identically distributed testing or uses an effective number of independent trials ($N_{\text{eff}} \le N$). Using $N_{\text{attempted}}$ is conservative (it provides an upper bound on search intensity and a lower bound on DSR).
3. **Out-of-Sample Validation**: A high DSR in backtesting is a necessary prerequisite, not a sufficient condition. All candidates selected by sweeps must still undergo Combinatorial Purged Cross-Validation (CPCV) and Walk-Forward Analysis prior to production consideration.
