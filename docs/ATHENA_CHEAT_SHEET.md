# ATHENA Operator Cheat Sheet

**For:** Hari Om (Operator & Quantitative Researcher)  
**Quick Context:** *"I haven't touched ATHENA for two weeks. What do I need to remember?"*  
**Repository Location:** `D:\Athena`  
**Master Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  

---

## 1. Quick Startup & Shutdown

```powershell
# Open terminal in D:\Athena
Set-Location -Path D:\Athena

# START WORKSPACE SERVER (http://127.0.0.1:8000)
.\scripts\start_athena.ps1

# STOP WORKSPACE SERVER
.\scripts\stop_athena.ps1
```

---

## 2. Health & Status Checks

```powershell
# Check server API status
curl http://127.0.0.1:8000/api/v1/dashboard/overview

# List all 24 canonical datasets
.\.venv312\Scripts\python.exe -m athena.cli dataset list

# Check Director state & pending approvals
.\.venv312\Scripts\python.exe -m athena.cli director status
```

---

## 3. Running Research

```powershell
# Run a single experiment
.\.venv312\Scripts\python.exe -m athena.cli run --config configs/experiments/my_experiment.yaml

# Run an automated parameter sweep
.\.venv312\Scripts\python.exe -m athena.cli sweep --config configs/sweeps/my_sweep.yaml

# Resume an interrupted sweep
.\.venv312\Scripts\python.exe -m athena.cli sweep --config configs/sweeps/my_sweep.yaml --resume
```

---

## 4. Querying the AI Scientist

```powershell
# Ask a research question
.\.venv312\Scripts\python.exe -m athena.cli scientist ask -q "Which session exhibits highest range expansion in EURUSD?"

# Generate experiment proposals
.\.venv312\Scripts\python.exe -m athena.cli scientist propose --limit 3
```

---

## 5. Backups & Disaster Recovery

```powershell
# Primary local backup (D:\Athena_Backups)
.\scripts\backup_athena.ps1

# Primary + Secondary replication to external NVMe (E:\Athena_Backups)
.\scripts\backup_athena.ps1 -EnableSecondaryReplication -SecondaryBackupPath "E:\Athena_Backups"
```

---

## 6. Codebase Verification Suite

```powershell
# Run all tests (832 passed)
.\.venv312\Scripts\python.exe -m pytest -m "not corpus and not live_nvidia" -q

# Run strict type checking (236 files)
.\.venv312\Scripts\python.exe -m mypy --strict src/

# Run linter
.\.venv312\Scripts\python.exe -m ruff check .

# Run dependency vulnerability audit
.\.venv312\Scripts\python.exe -m pip_audit --local --skip-editable
```

---

## 7. The 5 Golden Invariants

1. **NO LIVE TRADING**: ATHENA is strictly an offline research laboratory.
2. **DSR $\ge$ 0.95**: Never trust a backtest Sharpe ratio without Deflated Sharpe multiple testing correction.
3. **ZERO LOOKAHEAD LEAKAGE**: Feature transformers must use strictly past data (`audit_leakage=True`).
4. **PRIVATE DATA SEPARATION**: Never commit raw MT5 CSVs or Parquet files to Git.
5. **FROZEN R001/R002 & v1.0.0**: Historical empirical programs and release tag `v1.0.0` are immutable.
