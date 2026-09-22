# ATHENA Deep-Dive: Operations Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Laboratory Operator & System Administrator)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. Daily Operations Lifecycle

As the sole operator of ATHENA, your daily workflow follows this structured routine:

```text
Morning / Session Start:
1. Verify host environment (Python 3.12, D: drive disk space).
2. Launch workspace server (scripts/start_athena.ps1).
3. Confirm health via browser (http://127.0.0.1:8000).
4. Review system telemetry on Dashboard.

Research Execution:
5. Configure and execute experiments via CLI or UI.
6. Inspect generated tearsheets and verify DSR >= 0.95.
7. Document empirical observations.

Session End / Maintenance:
8. Graceful server shutdown (scripts/stop_athena.ps1).
9. Trigger primary local backup (scripts/backup_athena.ps1).
10. Periodic secondary replication to external media.
```

---

## 2. Server Management & Exact Commands

All commands must be executed in Windows PowerShell from repository root: `D:\Athena`.

### Launching the Workspace Server
```powershell
# Method 1: Using the native startup script (Recommended)
.\scripts\start_athena.ps1

# Method 2: Direct Uvicorn execution in Python 3.12 venv
.\.venv312\Scripts\python.exe -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```
- **Bound Interface**: `127.0.0.1:8000` (Strict loopback only).
- **Log Destination**: `D:\Athena\logs\athena_server.log`.

### Verifying Server Health
```powershell
# Check HTTP API response
curl -i http://127.0.0.1:8000/api/v1/dashboard/overview

# Check active listening port
Get-NetTCPConnection -LocalPort 8000
```

### Graceful Server Shutdown
```powershell
.\scripts\stop_athena.ps1
```
This script cleanly locates the active Uvicorn PID listening on port 8000 and issues a termination signal without corrupting open SQLite or file handles.

---

## 3. Windows Task Scheduler Automation

ATHENA provides native Windows Task Scheduler integration for automatic startup upon operator logon:

### Registering the Auto-Start Task
```powershell
# Run from an elevated Administrator PowerShell prompt:
.\scripts\register_athena_task.ps1
```
- **Task Name**: `ATHENA_Workspace_Server`
- **Trigger**: System logon of user `Hari Om Kumar`.
- **Action**: Runs `start_athena.ps1` in background with auto-restart on failure (up to 3 retries).

### Controlling the Scheduled Task
```powershell
# Start task manually
Start-ScheduledTask -TaskName "ATHENA_Workspace_Server"

# Stop task manually
Stop-ScheduledTask -TaskName "ATHENA_Workspace_Server"

# Query task status
Get-ScheduledTask -TaskName "ATHENA_Workspace_Server"
```

---

## 4. Backup & Disaster Recovery Flow

ATHENA implements a strictly decoupled two-tier backup architecture (`docs/BACKUP_RECOVERY.md`):

```mermaid
flowchart TD
    Start([Operator Triggers Backup]) --> Scan["1. Scan Authoritative Sources (datasets, artifacts, configs)"]
    Scan --> Exclude["2. Apply Exclusion Filter (.git, .venv, logs, secrets)"]
    Exclude --> Stage["3. Stage Archives in D:\\Athena_Backups\\.staging"]
    Stage --> Hash["4. Compute SHA-256 Hashes & Generate manifest.json"]
    Hash --> VerifyPrimary{"Primary Checksums Match?"}
    
    VerifyPrimary -->|No| FailPrimary["Abort: PRIMARY_BACKUP_FAILED (Code 1)"]
    VerifyPrimary -->|Yes| PublishPrimary["Atomic Move to D:\\Athena_Backups\\snapshots\\<id>"]
    PublishPrimary --> StatePrimary["State: PRIMARY_BACKUP_VERIFIED"]
    
    StatePrimary --> CheckSec{"-EnableSecondaryReplication Requested?"}
    CheckSec -->|No| DonePrimary([Primary Backup Complete])
    
    CheckSec -->|Yes| CheckDisk{"Secondary Path Accessible & >= 5GB Free?"}
    CheckDisk -->|No| FailSec["State: SECONDARY_UNAVAILABLE (Code 1)"]
    
    CheckDisk -->|Yes| CopySec["Copy to <Secondary>\\.staging\\<id>"]
    CopySec --> StreamSec["Stream SHA-256 Checksums Directly from Secondary Media"]
    StreamSec --> VerifySec{"Secondary Hashes Match Manifest?"}
    
    VerifySec -->|No| PurgeSec["Delete Corrupt Staging: SECONDARY_VERIFICATION_FAILED"]
    VerifySec -->|Yes| PromoteSec["Promote to <Secondary>\\snapshots\\<id>"]
    PromoteSec --> MarkComplete["Write .replication_complete & Apply Retention"]
    MarkComplete --> DoneFull([Full Tier 1 & Tier 2 Backup Complete])
```

### Executing Backups
```powershell
# 1. Primary Local Backup only (Tier 1 -> D:\Athena_Backups)
.\scripts\backup_athena.ps1

# 2. Primary + Secondary Offsite Replication (Tier 1 + Tier 2 -> E:\Athena_Backups)
.\scripts\backup_athena.ps1 -EnableSecondaryReplication -SecondaryBackupPath "E:\Athena_Backups"
```

### Full Disaster Recovery / Restoration
To restore a backup into a fresh or recovered directory:
```powershell
.\scripts\restore_athena.ps1 -BackupArchive "D:\Athena_Backups\snapshots\athena_backup_20260920_120000" -DestinationPath "D:\Athena"
```
The restore script extracts archives into an isolated temporary directory (`.restore_staging_<guid>`), verifies all SHA-256 file hashes against `manifest.json`, and only upon 100% verification promotes files into place. If any file is corrupted, staging is purged and destination is left untouched.

---

## 5. Operational Log Management

All server and background execution logs reside in:
`D:\Athena\logs\`

- `athena_server.log`: Uvicorn HTTP access and structured application logs.
- `backup.log`: Audit trail of all primary and secondary backup executions.

### Log Rotation & Disk Space Invariant
Logs should be inspected weekly. If `athena_server.log` exceeds 500 MB:
```powershell
# Archive old log
Move-Item -Path "D:\Athena\logs\athena_server.log" -Destination "D:\Athena\logs\athena_server_$(Get-Date -Format 'yyyyMMdd').log"
# Create empty replacement
New-Item -ItemType File -Path "D:\Athena\logs\athena_server.log" -Force
```
Ensure host NVMe drive `D:` always maintains at least 20 GB of free space for CPCV split generation and Parquet storage.
