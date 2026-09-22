# ATHENA Deep-Dive: Experiment Execution Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Quantitative Researcher)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. The Experiment Lifecycle

An **Experiment** is the atomic, reproducible unit of quantitative research in ATHENA:

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED: YAML / API Ingestion
    SUBMITTED --> VALIDATING_CONFIG: Pydantic Schema Check
    VALIDATING_CONFIG --> LOADING_DATA: Resolve Dataset ID
    LOADING_DATA --> CALCULATING_FEATURES: Causal Transformers
    CALCULATING_FEATURES --> GENERATING_SIGNALS: Strategy Signal Logic
    GENERATING_SIGNALS --> SIMULATING: Apply Slippage & Fees
    SIMULATING --> VALIDATING: Statistical Falsification (DSR / CPCV)
    VALIDATING --> PUBLISHED: Write Artifacts & SHA-256 Checksum
    
    VALIDATING_CONFIG --> FAILED: Invalid Config
    LOADING_DATA --> FAILED: Dataset Missing / Corrupt
    CALCULATING_FEATURES --> FAILED: Data Leakage Detected
    SIMULATING --> FAILED: Simulation Error
    VALIDATING --> FAILED: Validation Exception
    PUBLISHED --> [*]
    FAILED --> [*]
```

---

## 2. Anatomy of an Experiment Configuration YAML

Every experiment is fully specified by a declarative YAML file adhering to `athena.config.ExperimentConfig`:

```yaml
experiment_id: EXP_EURUSD_M15_VOL_BREAKOUT
description: "Test volatility breakout on EURUSD 15M with London session expansion"
author: "Hari Om"
tags: ["forex", "EURUSD", "volatility", "session"]

dataset:
  source_uri: "DS_000004"          # Canonical EURUSD 15M Dataset ID
  symbol: "EURUSD"
  start_date: "2020-01-01T00:00:00Z"
  end_date: "2025-12-31T23:59:59Z"

feature_pipeline:
  audit_leakage: true
  transformers:
    - name: "ATRFeatureTransformer"
      parameters:
        period: 14
    - name: "RollingVolatilityTransformer"
      parameters:
        window: 20

strategy:
  class_name: "TrendFollowingStrategy"
  parameters:
    fast_window: 10
    slow_window: 50

simulation:
  initial_capital: 100000.0
  slippage_model:
    impact_coefficient: 0.0001     # 1 pip linear slippage
  fee_model:
    maker_fee: 0.00002             # 0.2 bps commission
    taker_fee: 0.00005             # 0.5 bps commission

validation:
  validator_type: "statistical"    # Options: statistical, cpcv, walk_forward, monte_carlo
  confidence_level: 0.95
  benchmark_sharpe: 0.0
  trials_count: 50                 # Tracked for Deflated Sharpe calculation
```

---

## 3. Running an Experiment via CLI

Execute the experiment using the ATHENA CLI:
```powershell
.\.venv312\Scripts\python.exe -m athena.cli run `
  --config configs/experiments/my_experiment.yaml `
  --output artifacts/experiments
```

### Execution Output:
```text
Executing ATHENA v2 experiment using config: configs/experiments/my_experiment.yaml
Experiment 'EXP_EURUSD_M15_VOL_BREAKOUT' successfully executed!
SHA-256 Checksum: 8f2b7c4a1e9d30...
Artifact Directory: D:\Athena\artifacts\experiments\EXP_EURUSD_M15_VOL_BREAKOUT
```

---

## 4. Hyperparameter Optimization Sweeps (ENG-11)

When systematically exploring a parameter grid, use the Multi-Experiment Orchestrator (`athena.orchestration`):

### Sweep Configuration (`sweep_config.yaml`)
```yaml
sweep_id: SWP_EURUSD_M15_GRID
search_type: "grid"                # Options: grid, random, bayesian
base_experiment_config: "configs/experiments/my_experiment.yaml"
parameters:
  strategy.fast_window: [5, 10, 15, 20]
  strategy.slow_window: [30, 40, 50, 60]
trial_limits:
  max_trials: 16
```

### Executing the Sweep:
```powershell
.\.venv312\Scripts\python.exe -m athena.cli sweep `
  --config configs/sweeps/sweep_config.yaml `
  --output artifacts/sweeps
```

### Checkpoint & Resume:
If a long-running sweep is interrupted, resume it seamlessly:
```powershell
.\.venv312\Scripts\python.exe -m athena.cli sweep `
  --config configs/sweeps/sweep_config.yaml `
  --output artifacts/sweeps `
  --resume
```
The orchestrator reads `checkpoint.json` and continues from the exact trial where execution paused.

---

## 5. Artifact Verification & Reproducibility

Every experiment produces a sealed artifact bundle in `artifacts/experiments/<experiment_id>/`:
- `config.yaml`: The exact input specification.
- `cleaned_data.parquet`: The exact slice of market data used.
- `report.json`: Full metrics, trade log, and returns series.
- `report.md`: Lightweight summary.
- `tearsheet.html`: Standalone interactive visualization.
- `manifest.json`: List of all files with individual SHA-256 hashes.

To verify that an artifact has not been tampered with:
```powershell
Get-FileHash -Algorithm SHA256 artifacts/experiments/<id>/report.json
```
Compare the output against the hash recorded in `manifest.json`.
