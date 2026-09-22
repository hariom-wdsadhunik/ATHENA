# ATHENA Deep-Dive: Troubleshooting Manual

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Operator & Quantitative Researcher)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. Quick Diagnostic Matrix

When encountering an operational failure in ATHENA, consult this master diagnostic table:

| Subsystem | Symptom | Likely Cause | Diagnostic Command | Safe Resolution | What NOT to Do |
|---|---|---|---|---|---|
| **Server** | `Address already in use` (Port 8000) | A previous Uvicorn process failed to release port 8000. | `Get-NetTCPConnection -LocalPort 8000` | Run `.\scripts\stop_athena.ps1` | Do NOT change binding to `0.0.0.0` or change port arbitrarily. |
| **Server** | Server crashes on launch with ModuleNotFoundError | Python running outside the `.venv312` virtual environment. | `.\.venv312\Scripts\python.exe --version` | Always invoke `.\.venv312\Scripts\python.exe` directly. | Do NOT run with global system Python 3.14. |
| **Datasets** | Dataset status displays `UNAVAILABLE` | Physical Parquet file missing from `datasets/parquet/`. | Test file presence: `Test-Path datasets/parquet/DS_*.parquet` | Restore dataset from primary backup `D:\Athena_Backups`. | Do NOT delete dataset entries from `registry.json`. |
| **Datasets** | Dataset validation fails on import | Monotonicity violation or $High < Low$ in raw MT5 CSV. | Inspect error report from `athena dataset validate --path <csv>` | Sanitize MT5 export; filter corrupt ticks. | Do NOT bypass schema checks or disable `DataValidator`. |
| **Experiments** | `FeatureCalculationError: Lookahead detected` | A feature transformer referenced forward rows ($t+1$). | Check transformer `transform()` logic. | Ensure rolling windows use causal indices $[0:t]$. | Do NOT set `audit_leakage=False` to force a pass. |
| **Experiments** | Pipeline fails at Stage 6 (Validation) | DSR calculation failed due to 0 return variance. | Check `sim_result.trades_count`. | Strategy generated 0 trades; adjust signal thresholds. | Do NOT fabricate synthetic trades or fake metrics. |
| **Campaigns** | Campaign stuck in `AWAITING_APPROVAL` | Director generated an approval token requiring operator sign-off. | Run `athena director status` | Review proposal and run `athena director approve --token <token>` | Do NOT edit campaign ledger JSON directly. |
| **Campaigns** | Campaign marked `FAILED: Concurrency error` | Another campaign or sweep is already holding execution lock. | Check active running processes. | Wait for previous job to complete or restart server. | Do NOT run simultaneous conflicting sweeps on same dataset. |
| **Scientist** | `UncitedEvidenceError` | LLM proposed a factual metric not found in the catalog. | Check `logs/athena_server.log` for validation stack trace. | Allow Scientist to fallback to `DeterministicScientist`. | Do NOT disable `CitationValidator`. |
| **Scientist** | AI Scientist returns generic deterministic answers | `NVIDIA_API_KEY` missing, expired, or offline. | Inspect `.env` file for key. | Ensure valid key or continue with offline deterministic mode. | Do NOT commit API keys to Git. |
| **Security** | `429 Too Many Requests` | Token Bucket rate limiter exceeded on remote tunnel ingress. | Check client request frequency. | Wait 60 seconds for bucket replenishment. | Do NOT disable security middleware in production. |
| **Backups** | Primary backup fails with `Code 2: Mutex lock failed` | Another backup or replication job is currently running. | Check task manager for PowerShell processes. | Allow the active backup to finish. Mutex auto-clears. | Do NOT kill backup processes abruptly during I/O. |
| **Backups** | Secondary backup marked `SECONDARY_UNAVAILABLE` | External USB NVMe drive disconnected or $< 5.0$ GB free space. | Run `Get-PSDrive` to inspect free storage. | Connect external drive or clear stale files on secondary target. | Do NOT disable secondary verification checks. |
| **GitHub CI** | All GitHub Actions jobs red before runner starts | Account payment failure or spending limit set to $0 on GitHub. | Check job annotations via `gh api .../annotations`. | Update GitHub Settings → Billing & plans. | Do NOT weaken CI or remove test matrices. |

---

## 2. Diagnosing Server Failures

### Scenario: Uvicorn Exits Immediately Upon Startup
1. Inspect the server log:
   ```powershell
   Get-Content -Tail 50 -Wait D:\Athena\logs\athena_server.log
   ```
2. Verify virtual environment packages:
   ```powershell
   .\.venv312\Scripts\python.exe -m pip check
   ```
3. Test loading the FastAPI app in isolation:
   ```powershell
   .\.venv312\Scripts\python.exe -c "from athena.workspace.server.app import create_workspace_app; app = create_workspace_app(); print('App loaded successfully')"
   ```

---

## 3. Resolving Dataset Ingestion Errors

### Scenario: Inconsistent Timezone or Non-Monotonic Timestamps
MetaTrader 5 exports occasionally contain Daylight Saving Time (DST) jumps or out-of-order ticks:
```text
ValidationError: Timestamp at row 14205 is earlier than row 14204
```
**Resolution Procedure:**
1. Run the cleaner standalone:
   ```powershell
   .\.venv312\Scripts\python.exe -c "from athena.data.cleaner import DataCleaner; cleaner = DataCleaner(); print(cleaner)"
   ```
2. Re-export the data from MT5 using UTC server time.
3. Validate before importing:
   ```powershell
   .\.venv312\Scripts\python.exe -m athena.cli dataset validate --path "D:\Staging\raw_data.csv" --symbol "EURUSD" --timeframe "15m"
   ```

---

## 4. Recovering from an Interrupted Experiment Sweep

If an optimization sweep is interrupted (power outage, manual termination):
1. Locate the sweep directory: `artifacts/sweeps/<sweep_id>/`.
2. Verify that `checkpoint.json` exists.
3. Resume the sweep using the `-r` / `--resume` flag:
   ```powershell
   .\.venv312\Scripts\python.exe -m athena.cli sweep --config configs/sweeps/my_sweep.yaml --resume
   ```
4. The orchestrator skips all completed trials and resumes exactly where execution stopped.
