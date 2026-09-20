# ATHENA Production Backup & Disaster Recovery Architecture

## Overview
This document specifies the disaster recovery model, two-tier backup architecture, offsite secondary replication engine, and restoration procedures for the ATHENA Workspace Server (`D:\Athena`).

---

## 1. Storage Architecture & Scope

ATHENA implements a strictly decoupled two-tier backup and recovery architecture:

### Tier 1: Local Primary Backup
- **Primary Storage Target**: `D:\Athena_Backups\`
- **Source Repository Root**: `D:\Athena`
- **Execution Mechanism**: Native PowerShell engine (`scripts/backup_athena.ps1`, `scripts/restore_athena.ps1`)
- **Payload Scope**:
  - **Included (Authoritative Research State)**: Raw market data CSVs (`datasets/**/raw/`), dataset registry YAML/JSON (`datasets/dataset_registry.yaml`, `datasets/registry/registry.json`), dataset fingerprints, Parquet datasets, experiment catalog (`artifacts/catalog/`), active campaign ledgers (`artifacts/campaigns/`), knowledge graphs (`artifacts/knowledge/`), and configuration templates (`pyproject.toml`, `.env.example`, `docker-compose.yml`, `Dockerfile`).
  - **Excluded**: Virtual environments (`.venv312`), Git history (`.git`), build caches (`.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.hypothesis`), temporary test runs (`artifacts/tmp_pytest`), runtime logs (`logs/`), secrets, `.env`, `.env.*`, `.key`, `.pem`, tunnel secrets (`*tunnel_secret*`, `*.secret`), and API keys.

### Tier 2: Offsite Secondary Replication (ENG-31)
- **Secondary Target Abstraction**: Generic filesystem path representing physically separated storage (e.g., external USB 3.2 Gen 2 NVMe drive `E:\Athena_Backups`, secondary mount, or future UNC NAS target).
- **Execution Mechanism**: Dedicated replication engine (`scripts/replicate_athena_backup.ps1`) integrated with primary backup via `-EnableSecondaryReplication`.
- **Default State**: `SECONDARY_BACKUP_ENABLED = false` (disabled by default; primary backup remains 100% backward-compatible).
- **Decoupling Invariant**: Secondary replication executes **only** after a primary backup has been verified, atomically moved, and validated (`PRIMARY_BACKUP_VERIFIED`). A secondary failure **never** invalidates, deletes, or rolls back a successful primary backup.

> [!IMPORTANT]
> **Physical Media vs. Geographic Disaster Recovery**:
> An attached external USB/NVMe drive provides **physically independent media protection** against host drive (D:) failure when the storage device is disconnected or maintained on a separate storage bus.
> However, an attached USB drive does not protect against physical site disasters (flood, fire, physical theft). **True geographic disaster recovery requires physical separation and transport of the secondary storage media to an independent geographic location.**

---

## 2. Comprehensive 12-State Lifecycle Model

The backup and replication subsystem is governed by a deterministic 12-state finite state machine (FSM). This formally ratifies and harmonizes the architecture:

| State | Scope | Description | Exit Code |
| :--- | :--- | :--- | :---: |
| `PRIMARY_BACKUP_IN_PROGRESS` | Primary | Source inventory scanning, staging, archive compression in progress. | N/A |
| `PRIMARY_BACKUP_FAILED` | Primary | Primary source scan, compression, or verification failed. No secondary run. | `1` |
| `PRIMARY_BACKUP_VERIFIED` | Primary | Primary archives match manifest SHA-256; snapshot atomically published. | `0` |
| `SECONDARY_DISABLED` | Secondary | Secondary replication not requested (`-EnableSecondaryReplication` false). | `0` |
| `SECONDARY_UNAVAILABLE` | Secondary | Secondary drive path inaccessible, unwritable, or disk full (< 5.0 GB free). | `1` |
| `SECONDARY_REPLICATION_IN_PROGRESS`| Secondary | Manifest and archives currently copying to `<Secondary>\.staging\<backup_id>`. | N/A |
| `SECONDARY_REPLICATION_FAILED` | Secondary | I/O error or transfer failure during secondary copy. Staging purged. | `1` |
| `SECONDARY_VERIFYING` | Secondary | Direct SHA-256 checksum calculation streaming directly from secondary media. | N/A |
| `SECONDARY_VERIFICATION_FAILED` | Secondary | SHA-256 mismatch detected on secondary storage. Staging deleted immediately. | `1` |
| `SECONDARY_VERIFIED` | Secondary | All archives match manifest SHA-256; promoted to `<Secondary>\snapshots`. | N/A |
| `SECONDARY_CURRENT` | Secondary | `.replication_complete` marker written; retention applied; snapshot verified. | `0` |
| `SECONDARY_STALE` | Secondary | Snapshot verified but older than `$StaleThresholdHours` (default 48 hours). | `0` |

---

## 3. Storage Layout & Publication Invariant

### Directory Structure
```text
<SecondaryTarget>\
    .staging\
        <backup_id>\
            manifest.json
            archives\
                datasets.zip
                artifacts.zip
                config.zip
    snapshots\
        <backup_id>\
            manifest.json
            archives\
                datasets.zip
                artifacts.zip
                config.zip
            .replication_complete
```

### Publication Invariant
A secondary snapshot is **VALID** if and only if all of the following conditions hold simultaneously:
1. `manifest.json` exists, is well-formed JSON, and contains `verification_status == "VALIDATED"`.
2. `.replication_complete` exists in the snapshot root directory.
3. Every archive in `manifest.archive_inventory` exists in `archives/` with non-zero byte length.
4. The SHA-256 checksum calculated **directly from secondary storage** matches `manifest.json`.
5. The `manifest_sha256` recorded in `.replication_complete` exactly matches the physical `manifest.json`.

Incomplete transfers remain in `.staging\<backup_id>` and are **never** visible to restore operations. Abandoned staging directories older than 2 hours are automatically purged.

### Restoration Safety Invariant
To guard against partial overwrites, `scripts/restore_athena.ps1` extracts all archives into an isolated temporary staging directory (`.restore_staging_<guid>`), performs full post-extraction SHA-256 verification against the manifest `file_inventory`, and only upon 100% verification promotes the files to the final destination. If any archive is corrupted or a checksum mismatches, staging is purged and the target destination remains completely unmodified.

---

## 4. Concurrency Locking & Path Safety

### Global Mutex
- **Mutex Name**: `Global\ATHENA_BACKUP_ENGINE_MUTEX`
- **Timeout**: 5000 milliseconds (5 seconds).
- **Contention Behavior**: If another backup or replication process holds the mutex, the incoming process emits structured event `concurrency_lock_failed` and exits with **code 2** without modifying storage.
- **Abandoned Mutex Handling**: If a prior process terminated abnormally without releasing the mutex, the engine detects `AbandonedMutexException`, claims the lock safely, logs an advisory warning, and proceeds.

### Path Safety Safeguards
The secondary replication engine enforces strict path safety:
- **Absolute Paths Only**: Relative paths (e.g. `.\sec_backup`) and relative navigation (`..`) are rejected immediately with exit code 1.
- **Forbidden Root Protection**: The secondary target cannot match, be a parent of, or be nested inside:
  - Repository root (`D:\Athena`)
  - Primary backup root (`D:\Athena_Backups`)
- **Fail-Closed Space Safeguard**: Requires at least 5.0 GB free disk space on the secondary drive (`-SecondaryMinFreeSpaceGB 5.0`). Can be bypassed in isolated test environments with `-SecondaryMinFreeSpaceGB 0`.

---

## 5. Retention & Last-Known-Good Protection

- **Secondary Quota**: Retains the newest 3 valid secondary snapshots by default (`SECONDARY_RETENTION_COUNT = 3`).
- **Validity Gate**: Only snapshots satisfying the complete publication invariant count toward the retention quota.
- **Last-Known-Good Guard**: Retention **never** deletes the last remaining valid secondary snapshot, even if quota is set to 0 or 1.
- **Newest Generation Guard**: Retention **never** deletes the newest generation snapshot.
- **Pruning Order**: Oldest valid snapshots are pruned first after a new snapshot is validated and published.

---

## 6. Operational Commands

### A. Primary Backup (Standalone / Default)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup_athena.ps1 `
    -RepoRoot "D:\Athena" `
    -BackupRoot "D:\Athena_Backups" `
    -RetentionCount 7 `
    -MinFreeSpaceGB 2.0
```

### B. Integrated Primary Backup with Secondary Replication
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup_athena.ps1 `
    -RepoRoot "D:\Athena" `
    -BackupRoot "D:\Athena_Backups" `
    -EnableSecondaryReplication `
    -SecondaryTarget "E:\Athena_Backups" `
    -SecondaryRetentionCount 3 `
    -SecondaryMinFreeSpaceGB 5.0
```

### C. Standalone Secondary Replication of an Existing Primary Snapshot
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\replicate_athena_backup.ps1 `
    -PrimarySnapshotDir "D:\Athena_Backups\snapshots\ATHENA_BACKUP_20260908_120000_abcdef" `
    -SecondaryTarget "E:\Athena_Backups" `
    -RetentionCount 3 `
    -MinFreeSpaceGB 5.0
```

### D. Checking Secondary Snapshot Health & Staleness
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\replicate_athena_backup.ps1 `
    -SecondaryTarget "E:\Athena_Backups" `
    -CheckStatusOnly `
    -StaleThresholdHours 48.0
```

### E. Restoring from Primary Storage
```powershell
# Non-destructive test extraction:
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 `
    -BackupRoot "D:\Athena_Backups" `
    -Destination "D:\Athena_TestRestore"
```

### F. Disaster Recovery from Offsite Secondary Storage
```powershell
# Verifying secondary snapshot integrity:
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 `
    -BackupRoot "E:\Athena_Backups" `
    -FromSecondary `
    -VerifyOnly

# Full disaster recovery restoration:
powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 `
    -BackupRoot "E:\Athena_Backups" `
    -FromSecondary `
    -Destination "D:\Athena" `
    -Force
```

---

## 7. Disaster Recovery Runbooks

### Scenario 1: Process Crash / Machine Reboot
- **Impact**: Server process stops.
- **Recovery**: Automatic recovery via Windows Scheduled Task `ATHENA_Workspace_Server` or manual restart using `scripts/start_athena.ps1`. No data restoration required.

### Scenario 2: Campaign State Corruption
- **Impact**: Trial ledger (`ledger.jsonl`) or campaign spec becomes corrupt.
- **Recovery**: Run `restore_athena.ps1` targeting `artifacts/campaigns/` into a temporary directory, verify ledger formatting, and replace corrupted campaign directory.

### Scenario 3: Accidental File Deletion
- **Impact**: Research evidence or dataset file missing.
- **Recovery**: Run `restore_athena.ps1 -Destination D:\Athena_TestRestore`, locate deleted file in restored inventory, copy file back into `D:\Athena`.

### Scenario 4: Physical D: Drive Failure (Disaster Recovery via Secondary Media)
- **Impact**: Complete loss of physical D: drive hosting both `D:\Athena` and `D:\Athena_Backups`.
- **Recovery**:
  1. Replace failed physical storage device and format new volume as `D:\`.
  2. Clone repository code from GitHub: `git clone https://github.com/hariom-wdsadhunik/ATHENA.git D:\Athena`.
  3. Attach external secondary USB/NVMe drive (`E:\Athena_Backups`).
  4. Restore authoritative research state directly from secondary storage:
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\scripts\restore_athena.ps1 `
         -BackupRoot "E:\Athena_Backups" `
         -FromSecondary `
         -Destination "D:\Athena" `
         -Force
     ```
  5. Rebuild Python virtual environment:
     ```powershell
     uv venv .venv312 --python 3.12
     uv pip install -e ".[dev]"
     ```
  6. Run test suite to verify 100% research integrity:
     ```powershell
     .\.venv312\Scripts\pytest -q
     ```

---

## 8. Security & Secret Isolation

- `.env`, `.env.*`, `*.key`, `*.pem`, and `NVIDIA_API_KEY` are strictly excluded from both primary and secondary archives.
- No credentials, tokens, or environment dumps are written to `manifest.json`, `.replication_complete`, or structured event logs.
- Backup directories reside outside `src/athena/workspace/` and are isolated from FastAPI static file serving.
