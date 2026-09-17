# ATHENA v2 Private Host Deployment Guide

This guide details the steps required to deploy the **ATHENA Quantitative Research Platform** on a private compute host (Linux/Windows Server) backed by **FastAPI**, **Uvicorn**, **PyArrow**, and **Cloudflare Tunnel (`cloudflared`)** for secure access control with Cloudflare Access SSO.

---

## Architectural Invariants

1. **No Cloudflare Worker Compilation**: ATHENA runs natively in Python on private host hardware; Cloudflare provides encrypted ingress and SSO authentication only.
2. **Persistent Storage**: All `datasets/` (Parquet files) and `artifacts/` (JSON registries and campaign outputs) must be mapped to persistent NVMe disk storage.
3. **Secret Safety**: `NVIDIA_API_KEY` resides strictly in server process environment variables; it is never exposed in client assets or build outputs.
4. **Historical Backtesting Isolation**: ATHENA executes 100% offline historical research and simulation; zero live trading channels exist.

---

## 1. Environment Preparation

### System Requirements
- **OS**: Ubuntu Server 22.04 / 24.04 LTS or Windows Server 2022 / Windows 11 Pro
- **CPU**: 4 vCPU minimum (8+ vCPU recommended for fast CPCV split processing)
- **RAM**: 8 GB minimum (16 GB recommended)
- **Disk**: 20 GB NVMe minimum (50–100 GB NVMe recommended)
- **Python**: Python 3.11 or 3.12

### Setup Environment
```bash
git clone https://github.com/hariom-wdsadhunik/ATHENA.git
cd ATHENA

python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -e .
```

### Environment File
Copy `.env.example` to `.env` and set your API keys:
```bash
cp .env.example .env
```
Edit `.env`:
```env
NVIDIA_API_KEY=nvapi-your-real-nvidia-key
ATHENA_HOST=127.0.0.1
ATHENA_PORT=8000
```

---

## 2. Server Execution

### Direct Uvicorn Startup (Python 3.12 Production Venv)
```bash
.\.venv312\Scripts\python.exe -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```

### ATHENA PowerShell Startup Script
```powershell
.\scripts\start_athena.ps1
```
*Logs server output cleanly to `D:\Athena\logs\athena_server.log` on D: drive.*

### ATHENA Graceful Shutdown Script
```powershell
.\scripts\stop_athena.ps1
```

---

## 3. Windows Service Strategy (Native Task Scheduler)

ATHENA uses native PowerShell wrapper scripts and Windows Task Scheduler (`schtasks`) to manage auto-start and failure recovery without third-party software:

### Register Auto-Start Task
```powershell
.\scripts\register_athena_task.ps1
```
*Registers `ATHENA_Workspace_Server` scheduled task that automatically launches Uvicorn on system logon with 3-retry auto-restart on failure.*

### Start / Stop Task
```powershell
Start-ScheduledTask -TaskName "ATHENA_Workspace_Server"
Stop-ScheduledTask -TaskName "ATHENA_Workspace_Server"
```

---

## 4. Linux Daemon Setup (`systemd`)

Create `/etc/systemd/system/athena.service`:
```ini
[Unit]
Description=ATHENA Quantitative Research Workspace Server
After=network.target

[Service]
Type=simple
User=athena
WorkingDirectory=/opt/athena/ATHENA
EnvironmentFile=/opt/athena/ATHENA/.env
ExecStart=/opt/athena/ATHENA/.venv/bin/python -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable athena
sudo systemctl start athena
sudo systemctl status athena
```

---

## 4. Cloudflare Ingress Setup (`cloudflared`)

### Quick Tunnel (Ad-Hoc Testing & Development)
For immediate, temporary testing without a saved configuration:
```bash
cloudflared tunnel --url http://127.0.0.1:8000
```

---

### Production Setup: Named Tunnel (`cloudflared tunnel run <TUNNEL_NAME>`)

#### Step 1: Install Cloudflare Tunnel Daemon
```bash
# On Ubuntu:
curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared.deb
```

#### Step 2: Authenticate & Create Named Tunnel
```bash
cloudflared tunnel login
cloudflared tunnel create <TUNNEL_NAME>
```

#### Step 3: Configure Ingress (`~/.cloudflared/config.yml`)
```yaml
tunnel: <TUNNEL_ID>
credentials-file: /root/.cloudflared/<TUNNEL_ID>.json

ingress:
  - hostname: athena.yourdomain.com
    service: http://127.0.0.1:8000
  - service: http_status:404
```

#### Step 4: Run Named Tunnel as Service
```bash
cloudflared tunnel route dns <TUNNEL_NAME> athena.yourdomain.com
cloudflared tunnel run <TUNNEL_NAME>
# Or install as system daemon:
cloudflared service install
sudo systemctl start cloudflared
```

#### Step 5: Configure Cloudflare Access SSO
In Cloudflare Zero Trust Dashboard:
1. Navigate to **Access** -> **Applications**.
2. Add a Self-Hosted Application: Domain `athena.yourdomain.com`.
3. Add Identity Provider policy (Google Workspace, GitHub, or One-Time PIN).
4. Users visiting `https://athena.yourdomain.com` will be authenticated via Cloudflare Access before reaching your private Uvicorn server.

---

## 5. Verification

Check top-level health check:
```bash
curl http://127.0.0.1:8000/api/v1/health
```
Expected output:
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "environment": "production",
  "experiments_count": 0
}
```

---

## 6. Backup & Disaster Recovery (DEPLOY-02.4 & ENG-31)

ATHENA includes native PowerShell backup, secondary replication, and restore tooling to preserve authoritative research state (`datasets/` and `artifacts/`) under local storage (`D:\Athena_Backups\`) and offsite secondary storage (e.g. external USB/NVMe `E:\Athena_Backups\`).

### Create Atomic Local Backup (Default / Primary Only)
```powershell
.\scripts\backup_athena.ps1 -RepoRoot "D:\Athena" -BackupRoot "D:\Athena_Backups" -RetentionCount 7
```

### Create Local Backup with Automated Offsite Secondary Replication
```powershell
.\scripts\backup_athena.ps1 -RepoRoot "D:\Athena" -BackupRoot "D:\Athena_Backups" `
    -EnableSecondaryReplication -SecondaryTarget "E:\Athena_Backups" -SecondaryRetentionCount 3
```

### Replicate Existing Primary Snapshot to Secondary Storage
```powershell
.\scripts\replicate_athena_backup.ps1 -PrimarySnapshotDir "D:\Athena_Backups\snapshots\<backup_id>" `
    -SecondaryTarget "E:\Athena_Backups" -RetentionCount 3
```

### Verify Snapshot Integrity (Primary or Secondary)
```powershell
# Verify primary snapshot:
.\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -VerifyOnly

# Verify secondary snapshot with strict publication invariant check:
.\scripts\restore_athena.ps1 -BackupRoot "E:\Athena_Backups" -FromSecondary -VerifyOnly
```

### Restore to Isolated Directory or Disaster Recovery Destination
```powershell
# Non-destructive test extraction:
.\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -Destination "D:\Athena_TestRestore"

# Full disaster recovery from offsite secondary media:
.\scripts\restore_athena.ps1 -BackupRoot "E:\Athena_Backups" -FromSecondary -Destination "D:\Athena" -Force
```

For complete documentation, 12-state lifecycle specifications, and disaster recovery scenarios, see [`docs/BACKUP_RECOVERY.md`](file:///D:/Athena/docs/BACKUP_RECOVERY.md).

---

## 7. Private Cloudflare Zero Trust & WARP Remote Access (DEPLOY-02.5)

ATHENA uses Cloudflare Zero Trust and WARP Private Network Tunnels to provide $0 domain-free, end-to-end encrypted remote access to the workspace without exposing port 8000 to the public internet or local physical LAN.

### Key Architectural Characteristics
- **Zero Domain Spend**: Uses Cloudflare Zero Trust Team domain (`wdsadhunik.cloudflareaccess.com`) and Private DNS (`athena.internal`).
- **Strict Loopback Binding**: FastAPI/Uvicorn remains bound strictly to `127.0.0.1:8000`.
- **Perimeter Identity Control**: Restricts device enrollment and network access to `wdsadhunik@gmail.com`.
- **Credential Storage**: Tunnel configuration and credentials reside strictly in `C:\ProgramData\cloudflared\` outside git tracking and local backups.

### Quick Start Commands
```powershell
# 1. Install cloudflared daemon
winget install --id Cloudflare.cloudflared -e --accept-package-agreements --accept-source-agreements

# 2. Production configuration at C:\ProgramData\cloudflared\config.yml
# warp-routing:
#   enabled: true
# ingress:
#   - hostname: athena.internal
#     service: http://127.0.0.1:8000
#   - service: http_status:404

# 3. Connect Cloudflare WARP client on remote device to team 'wdsadhunik'
# 4. Open browser to http://athena.internal:8000
```


