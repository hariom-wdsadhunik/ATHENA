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

---

## 8. Remote API Ingress Rate Limiting & Zero Trust Ingress Validation (ENG-32 / ENG-32.1)

ATHENA implements application-layer defense-in-depth on loopback `127.0.0.1:8000` via `AthenaSecurityMiddleware` (`src/athena/workspace/server/middleware/security.py`). It protects local and remote research workloads against denial-of-service, request bursts, concurrent job exhaustion, and unauthenticated ingress.

### 8.1 Dual-Zone Ingress Trust Model

Incoming requests are partitioned into two mutually exclusive zones:
1. **`LOCAL_HOST` Zone**:
   - Connection arrives from loopback (`127.0.0.1`, `::1`, `localhost`, `testclient`) with **no** `X-Athena-Tunnel-Secret` header.
   - Assigned identity: `localhost`.
   - **Localhost Spoofing Protection**: Any naked `Cf-Access-Authenticated-User-Email` header arriving on `LOCAL_HOST` is strictly ignored for identity resolution, preventing local header spoofing. `LOCAL_HOST` is strictly a host trust boundary.
2. **`REMOTE_TUNNEL` Zone**:
   - Connection arrives with an `X-Athena-Tunnel-Secret` header, providing a trusted tunnel-origin signal.
   - Validated against process environment variable `ATHENA_TUNNEL_SECRET` using timing-safe `hmac.compare_digest`. Invalid or forged secret returns **HTTP 403 Forbidden** (generic response; does not expose whether the secret is configured).
   - **Cloudflare Access-Provided Identity**: Conditionally trusted after successful tunnel-secret validation. Requires a valid RFC 5322 formatted email in `Cf-Access-Authenticated-User-Email`. Missing identity header returns **HTTP 401 Unauthorized**; malformed email returns **HTTP 401 Unauthorized**. ATHENA does not cryptographically verify the Cloudflare identity.
3. **Direct External Connections**:
   - Any non-loopback IP attempting direct ingress is rejected immediately with **HTTP 403 Forbidden**.

### 8.2 CSPRNG Shared Secret Generation (Windows / PowerShell)

To generate the production tunnel secret, use the Windows `.NET` Cryptographically Secure Pseudo-Random Number Generator (`RandomNumberGenerator`):

```powershell
# Cryptographically secure 256-bit (32-byte) Base64 secret generation
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = New-Object byte[] 32
$rng.GetBytes($bytes)
$secret = [Convert]::ToBase64String($bytes)
Write-Output "ATHENA_TUNNEL_SECRET=$secret"
```

Storage standard:
- Store production secrets in `C:\ProgramData\cloudflared\athena_tunnel_secret.txt` with restrictive NTFS ACLs (`Administrators` and `SYSTEM` read-only).
- **Backup Exclusion**: `C:\ProgramData\cloudflared\` is located outside the ATHENA repository (`D:\Athena`) and is never included in primary or secondary backups. Furthermore, `$excludedRegex` in `scripts/backup_athena.ps1` explicitly excludes `.*tunnel_secret.*` and `\.secret$`, ensuring tunnel secrets cannot enter primary or secondary backup snapshots.

Set this secret in ATHENA's `.env` or system environment:
```env
ATHENA_TUNNEL_SECRET=YOUR_GENERATED_BASE64_SECRET
```

### 8.3 Cloudflare Tunnel Ingress Blueprint (`config.yml`)

Configure `cloudflared` to inject the secret into all loopback requests forwarded to ATHENA:

File: `C:\ProgramData\cloudflared\config.yml`
```yaml
tunnel: <YOUR-TUNNEL-UUID>
credentials-file: C:\ProgramData\cloudflared\<YOUR-TUNNEL-UUID>.json
warp-routing:
  enabled: true

ingress:
  - hostname: athena.internal
    service: http://127.0.0.1:8000
    originRequest:
      customHeaders:
        X-Athena-Tunnel-Secret: "YOUR_GENERATED_BASE64_SECRET"
  - service: http_status:404
```

### 8.4 Resource Protection Tiers (Token Bucket Limiter)

ATHENA implements a thread-safe in-memory Token Bucket rate limiter (`TokenBucketLimiter`) with monotonic time accounting (`time.monotonic()`), capped to 2,000 active keys with 300s idle TTL and LRU/stale eviction.

The following initial values are approved operational defaults (not empirically derived values). They remain configurable via environment variables (`ATHENA_RATE_LIMIT_<TIER>_RATE` and `ATHENA_RATE_LIMIT_<TIER>_BURST`):

| Tier | Name | Target Endpoints | Rate | Burst | Purpose |
|:---:|---|---|:---:|:---:|---|
| **Tier 0** | `HEALTH` | `GET /api/v1/health` | 120/min | 20 | High-frequency deployment and readiness probes |
| **Tier 1** | `STATIC_ASSET` | `/`, `/favicon.ico`, `/static/*` | 300/min | 50 | UI HTML, CSS, JavaScript delivery |
| **Tier 2** | `STANDARD_READ` | `GET /api/v1/*` (catalog, dashboard, experiments) | 120/min | 30 | Standard research data exploration |
| **Tier 3** | `EXPENSIVE_OPERATION` | `POST /api/v1/research/validate`, `POST /api/v1/experiments/compare`, `GET /api/v1/catalog/compare`, `GET /api/v1/catalog/pareto`, `GET /api/v1/intelligence/*`, `GET /api/v1/datasets/{id}/exploration`, `GET /api/v1/reports/sweeps/*`, `POST /api/v1/scientist/*`, `POST /api/v1/storage/verify/*` | 30/min | 5 | Resource-heavy computations, sweeps, sensitivity, AI reasoning |
| **Tier 4** | `EXECUTION` | `POST /api/v1/research/submit`, `POST /api/v1/campaigns/{id}/start` | 6/min | 2 | Quantitative research execution triggers |
| **Tier 5** | `ADMIN_MUTATION` | `POST /api/v1/campaigns`, `POST /api/v1/director/*`, `POST /api/v1/datasets/import`, deletes, pauses, cancels | 20/min | 5 | Administrative campaign and system state mutations |

*Rate Limit Headers*: Successful requests include `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY`. When rate limits are exceeded, ATHENA returns `HTTP 429 Too Many Requests` with a standard `Retry-After: <seconds>` header.

### 8.5 Scoped Research Execution Concurrency Guard

To prevent CPU starvation and thread saturation on host compute:
- `POST /api/v1/research/submit` and `POST /api/v1/campaigns/{id}/start` evaluate active research jobs.
- If any job is currently in state `VALIDATING`, `GENERATING`, `RUNNING`, or `ANALYZING`, incoming execution requests are rejected fail-closed with `HTTP 429 Too Many Requests` and `Retry-After: 30`.
- **Explicit Exemptions**: `POST /api/v1/campaigns/{id}/pause`, `POST /api/v1/research/jobs/{id}/cancel`, `POST /api/v1/research/validate`, and all read/monitoring endpoints remain fully available at all times. There is no global execution lock.

### 8.6 WebSocket Connection Limits (`/ws/events`)

Real-time telemetry subscriptions on `/ws/events` enforce connection ceilings:
- **Per-Client Limit**: Maximum 5 concurrent WebSocket connections per client identity.
- **Total Ceiling**: Maximum 15 concurrent WebSocket connections system-wide.
- **Fail-Closed Rejection**: Connections exceeding limits are closed with **WebSocket Status Code 1008 (Policy Violation)** *before* `websocket.accept()`, guaranteeing zero connection leaks.
- Cleanup occurs deterministically in a `finally` block on disconnect. Authentication semantics match HTTP.

### 8.7 CORS Hardening & Preflight Security Boundary

CORS restricts browser cross-origin access from wildcard `*` to approved internal origins:
- `http://127.0.0.1:8000`
- `http://localhost:8000`
- `http://athena.internal:8000`
- `https://athena.internal:8000`
- Custom origins configured via `ATHENA_ALLOWED_ORIGINS` (comma-separated).

**Middleware Ordering and Preflight Semantics**:
- `CORSMiddleware` wraps `AthenaSecurityMiddleware` (outer layer).
- Browser preflight `OPTIONS` requests from allowed origins are handled directly by `CORSMiddleware`, returning `200 OK` with CORS headers and zero application payload. Disallowed origins receive `400 Bad Request` without CORS headers.
- Direct non-loopback connections attempting `OPTIONS` are intercepted by `AthenaSecurityMiddleware` and rejected with **HTTP 403 Forbidden**.
- Non-preflight `OPTIONS` requests reach FastAPI route handlers and return `405 Method Not Allowed`, ensuring `OPTIONS` can never execute quantitative research or access protected application functionality.

> [!NOTE]
> CORS restricts browser cross-origin access; it does not provide independent CSRF protection.

### 8.8 Secret Rotation & Operational Procedure

To rotate `ATHENA_TUNNEL_SECRET` without downtime:
1. Generate new secret via CSPRNG script (§8.2).
2. Update `config.yml` under `C:\ProgramData\cloudflared\config.yml` with the new secret.
3. Restart `cloudflared` service: `Restart-Service cloudflared`.
4. Update `.env` with new secret and reload ATHENA: `.\scripts\start_athena.ps1`.

### 8.9 Security Residual Risk & Boundary Analysis

- **Application-Layer Defense-in-Depth**: ATHENA implements application-layer defense-in-depth on loopback. It does not protect against a compromised ATHENA host.
- **Host Compromise Risk**: A process that can read the tunnel secret from the host can forge the tunnel-origin signal and fabricate the Cloudflare identity header. ENG-32 does not provide OS-level process isolation.
- **In-Memory Rate Limiter Reset**: If the Uvicorn process restarts, in-memory token buckets reset to initial burst capacity. Given the single-instance workstation deployment, this is acceptable.
- **No JWT Cryptographic Verification**: Ingress authentication relies on timing-safe shared secret comparison and conditionally trusted Cloudflare headers. ATHENA does not verify cryptographic signatures on Cloudflare Access JWTs.



