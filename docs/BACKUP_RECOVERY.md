# ATHENA Production Backup & Recovery Architecture

## Overview
This document specifies the disaster recovery model, backup architecture, and restoration procedures for the ATHENA Workspace Server (`D:\Athena`).

---

## 1. Primary Architecture & Scope

- **Primary Storage Target**: `D:\Athena_Backups\`
- **Source Repository Root**: `D:\Athena`
- **Execution Mechanism**: Native PowerShell scripts (`scripts/backup_athena.ps1`, `scripts/restore_athena.ps1`)
- **Payload Classification**:
  - **Included (Authoritative Data)**: Raw market data CSVs (`datasets/**/raw/`), dataset registry YAML/JSON (`datasets/dataset_registry.yaml`, `datasets/registry/registry.json`), dataset fingerprints, Parquet datasets, experiment catalog (`artifacts/catalog/`), active campaign ledgers (`artifacts/campaigns/`), knowledge graphs (`artifacts/knowledge/`), and configuration templates (`pyproject.toml`, `.env.example`, `docker-compose.yml`, `Dockerfile`).
  - **Excluded**: Virtual environments (`.venv312`), Git history (`.git`), build caches (`.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.hypothesis`), temporary test runs (`artifacts/tmp_pytest`), runtime logs (`logs/`), secrets, `.env`, `.env.*`, and API keys.

> [!WARNING]
> **Physical Drive Loss Limitation**:
> Local backups stored on `D:\Athena_Backups\` reside on the same physical D: drive as the primary ATHENA data. Storing snapshots locally protects against accidental file deletion, state corruption, or software regression, but **does NOT protect against physical D: drive failure**.
> For complete drive-failure protection, `D:\Athena_Backups\` must be periodically mirrored to offsite or external secondary storage.

---

## 2. RPO and RTO Targets

```
PROPOSED ENGINEERING TARGETS:
- Recovery Point Objective (RPO):
  - Authoritative Datasets & Catalog: RPO = 0 (Zero loss acceptable)
  - Active Campaign Execution State: RPO <= 1 hour (Max 1 hour trial loss)
- Recovery Time Objective (RTO):
  - Local Verification / Restore: RTO <= 15 minutes
  - Full Host Drive Replacement: RTO <= 60 minutes
```

---

## 3. Operational Commands

### A. Performing a Manual Backup
To trigger a byte-preserving atomic snapshot:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup_athena.ps1 -RepoRoot "D:\Athena" -BackupRoot "D:\Athena_Backups" -RetentionCount 7 [-MinFreeSpaceGB 2.0]
```

- **Disk Space Safeguard (`-MinFreeSpaceGB [double]`)**:
  - **Default Production Behavior**: Enforces a strict default 2.0 GB minimum free disk space safeguard on the target backup drive (`-MinFreeSpaceGB 2.0`). If the destination volume has less than 2.0 GB free space, the script immediately aborts with exit code 1, preventing disk exhaustion.
  - **Test Environment Isolation**: In isolated test suites where temporary directories execute on space-constrained volumes (e.g. `C:\` temp directories), tests explicitly supply `-MinFreeSpaceGB 0` to isolate testing from environmental disk constraints while regression tests assert production fail-closed enforcement (TASK-01 resolution).
- Creates a 2-phase staging directory under `D:\Athena_Backups\.staging\<backup-id>`.
- Calculates SHA256 hashes for source files and compressed archives (`datasets.zip`, `artifacts.zip`).
- Atomically finalizes the snapshot into `D:\Athena_Backups\snapshots\<backup-id>\`.
- Enforces a default 7-snapshot retention quota.

### B. Verifying Snapshot Integrity
To verify manifest and SHA256 archive checksums without extracting data:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -VerifyOnly
```

### C. Restoring into an Isolated Directory
To extract a backup snapshot into a safe, non-destructive test directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -Destination "D:\Athena_TestRestore"
```

### D. Destructive Overwrite into Live Repository
To restore directly over live repository paths (requires explicit `-Force` safeguard):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -Destination "D:\Athena" -Force
```

---

## 4. Disaster Recovery Scenarios

### Scenario 1: Process Crash / Machine Reboot
- **Impact**: Server process stops.
- **Recovery**: Automatic recovery via Windows Scheduled Task `ATHENA_Workspace_Server` or manual restart using `scripts/start_athena.ps1`. No data restoration required.

### Scenario 2: Campaign State Corruption
- **Impact**: Trial ledger (`ledger.jsonl`) or campaign spec becomes corrupt.
- **Recovery**: Run `restore_athena.ps1` targeting `artifacts/campaigns/` into a temporary directory, verify ledger formatting, and replace corrupted campaign directory.

### Scenario 3: Accidental File Deletion
- **Impact**: Research evidence or dataset file missing.
- **Recovery**: Run `restore_athena.ps1 -Destination D:\Athena_TestRestore`, locate deleted file in restored inventory, copy file back into `D:\Athena`.

### Scenario 4: Physical D: Drive Failure
- **Impact**: Entire D: drive lost.
- **Recovery**: Replace hardware, clone git repository from GitHub (`https://github.com/hariom-wdsadhunik/ATHENA.git`), restore latest offsite copy of `D:\Athena_Backups\` to new D: drive, rebuild `.venv312` via `uv venv .venv312 --python 3.12`.

---

## 5. Security & Secret Isolation

- `.env`, `.env.*`, `*.key`, `*.pem`, and `NVIDIA_API_KEY` are strictly excluded from backup archives.
- `D:\Athena_Backups\` is stored outside `src/athena/workspace/` and is isolated from FastAPI static file serving.
