# ATHENA Private Deployment Readiness Audit

**Document Status:** Complete & Verified  
**Audit Target Commit:** `8596385`  
**Scope:** Private Personal Deployment Readiness Audit Only (Zero Source Code Changes)  
**Author:** ATHENA Implementation Engineering  

---

## 1. Intended Use

ATHENA is designed exclusively for **PRIVATE / PERSONAL QUANTITATIVE RESEARCH USE**.

* **Target Deployment Model:** Single-owner private instance.
* **Non-Goals:** Public SaaS product, multi-tenant customer platform, public user authentication system, or live broker trade execution engine.
* **Core Function:** Autonomous historical quantitative research, feature engineering, backtesting, statistical validation, campaign execution, and research knowledge synthesis.

---

## 2. Current Architecture

The ATHENA v3 system architecture follows a clean 9-Level Layered Architecture:

```
+-----------------------------------------------------------------------------------+
|                        Layer 8: ATHENA CLI & Workspace Web UI                     |
|  - Typer CLI (`athena workspace start`)                                           |
|  - FastAPI Server (`src/athena/workspace/server/app.py`)                          |
|  - SPA Frontend (`src/athena/workspace/static/`)                                  |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|               Autonomous Research Loop (Director, Scientist, Campaigns)           |
|  - Director FSM (`src/athena/director/`)                                          |
|  - AI Scientist Reasoning (`src/athena/scientist/`)                               |
|  - Execution Engine (`src/athena/research/execution.py`)                           |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|              Quantitative Engine (Data, Features, Strategy, Validation)            |
|  - PyArrow DataLoader, NumPy Vectorized Features, Simulator Engine                |
|  - Walk Forward, CPCV, Monte Carlo Validation Engines                             |
|  - File-Based Persistence (`artifacts/`, `data/`)                                 |
+-----------------------------------------------------------------------------------+
```

---

## 3. Runtime Dependencies

* **Language Runtime:** Python 3.14+ (or Python 3.11+ x86_64).
* **C-Extension Libraries:** `numpy>=1.26.0`, `pyarrow>=15.0.0`, `pydantic>=2.7.0`, `scipy>=1.12.0`.
* **Server Framework:** `fastapi>=0.115.0`, `uvicorn>=0.30.0`, `starlette>=0.38.0`.
* **CLI Framework:** `typer>=0.12.0`.
* **Testing & Quality:** `pytest`, `mypy`, `ruff`, `hypothesis`.

---

## 4. Local Path Dependencies

A comprehensive code search was conducted across `src/athena/` for hardcoded local operating system paths:

* **`D:\Athena` / `C:\...` Paths:** **ZERO hardcoded OS paths in `src/athena/`**. All file paths are constructed dynamically relative to `root_dir` using `pathlib.Path`.
* **Network Host Bindings:** `src/athena/cli.py` defaults `--host` to `127.0.0.1`, which is fully configurable via command line (`athena workspace start --host 0.0.0.0 --port 8000`).
* **WebSocket Bindings:** `src/athena/workspace/static/js/ws.js` constructs WebSocket URLs dynamically from `window.location.host`, supporting any host domain or Cloudflare Tunnel host out of the box.

---

## 5. Persistence

* **Storage Format:** Local JSON files (`artifacts/knowledge/`, `artifacts/campaigns/`, `artifacts/director/`, `artifacts/catalog/`) and Parquet binary tables (`data/processed/`).
* **Atomic Persistence:** All state mutators write to temporary `.tmp` files before executing atomic `os.replace` operations, guaranteeing crash resilience.
* **Concurrency:** Thread-safe single-node execution. Designed for single-instance compute hosts.
* **Restart Behavior:** `RehydrationSupervisor` rehydrates campaign ledgers, Director FSM state, and Knowledge Graph artifacts on startup automatically.

---

## 6. Dataset Storage

* **Format:** High-frequency MT5 OHLCV market time-series stored as compressed Apache Parquet tables (`.parquet`).
* **Access Pattern:** Zero-copy PyArrow table slicing (`pyarrow.dataset`).
* **Storage Requirement:** 10 GB – 50 GB NVMe SSD space depending on symbol count and timeframe resolution (1m vs 5m).
* **Privacy Requirement:** Market datasets are proprietary research assets and must remain strictly on private compute storage.

---

## 7. Research Execution Requirements

Quantitative research jobs (CPCV splits, Monte Carlo resampling, zero-leakage feature generation) are **CPU-intensive and memory-bound**:

* Requires native C-extension execution (`numpy`, `pyarrow`).
* Requires long-running background worker threads (campaigns can run for minutes to hours).
* Requires direct access to local memory and local filesystem artifacts.

---

## 8. Cloudflare Compatibility

| Application Layer | Cloudflare Hosting Compatibility | Recommendation |
| :--- | :--- | :--- |
| **Frontend Static Assets** | **Fully Compatible** (Cloudflare Pages / CDN) | Serve via Cloudflare Pages or proxy via Cloudflare Tunnel |
| **Workspace REST APIs** | **Incompatible with Edge Workers** | Run FastAPI / Uvicorn on compute host behind Cloudflare Tunnel |
| **Research Execution Engine** | **INCOMPATIBLE with Edge Runtime** | Must run on dedicated compute host (Local PC or Linux VM) |
| **Private Access Control** | **Fully Compatible** (Cloudflare Access) | **RECOMMENDED:** Secure workspace via Cloudflare Access SSO |

---

## 9. Private Access Requirements

To secure personal access over the internet without exposing raw ports:

1. **Cloudflare Tunnel (`cloudflared`):** Establishes an outbound encrypted tunnel from the host to Cloudflare, eliminating open inbound firewall ports.
2. **Cloudflare Access (Zero Trust):** Enforces Single Sign-On (SSO) authentication (e.g. Google or GitHub identity) before granting HTTP access to the workspace.
3. **HTTPS / TLS:** Automatic SSL certificate termination provided by Cloudflare.
4. **CORS Hardening:** Update `create_workspace_app` CORS policy from `allow_origins=["*"]` to the owner's explicit domain when deployed.

---

## 10. Secrets

* **Committed Credentials:** **ZERO committed API keys, tokens, or credentials** in the repository.
* **Environment Variables:** Optional keys (e.g. `OPENAI_API_KEY` for future AI Scientist integrations) are read from standard environment variables.

---

## 11. Backup / Recovery

* **Critical Data Targets:**
  * `artifacts/` (campaigns, experiments, knowledge graph, director state)
  * `data/` (datasets, raw and processed Parquet files)
  * `config/` (yaml research configurations)
* **Backup Strategy:** Daily automated `rsync` or compressed `.tar.gz` archive of `artifacts/` and `config/`.

---

## 12. Resource Requirements

| Resource | Minimum Requirement | Recommended Specification |
| :--- | :--- | :--- |
| **CPU** | 2 vCPUs (x86_64) | 4–8 vCPUs (Intel Core / AMD Ryzen / Xeon) |
| **RAM** | 4 GB RAM | 8–16 GB RAM |
| **Disk** | 20 GB SSD | 50–100 GB NVMe SSD |
| **OS** | Windows 10/11 / Ubuntu 22.04 LTS | Ubuntu 22.04 LTS / Windows Server |

---

## 13. Deployment Options

* **Option A: Cloudflare-Only (Edge Workers)** — **REJECTED**. Cloudflare Workers cannot run Python C-extensions or long-running backtest computations.
* **Option B: Cloudflare Access + Private Cloud VM (AWS/Hetzner)** — **APPROVED**. High availability, remote access from anywhere.
* **Option C: Single Private Bare-Metal Server** — **APPROVED**. Maximum compute performance for heavy workloads.
* **Option D: Local Workstation + Cloudflare Tunnel** — **RECOMMENDED FOR PERSONAL USE**. Zero hosting cost, maximum CPU performance on existing hardware, 100% private.

---

## 14. Recommended Architecture

**OPTION D: Local Workstation + Cloudflare Tunnel & Cloudflare Access**

```
+-----------------------------------------------------------------------------------+
|                        Owner Device (Laptop / Phone / Tablet)                     |
+-----------------------------------------------------------------------------------+
                                         |
                             HTTPS (Cloudflare Access SSO)
                                         v
+-----------------------------------------------------------------------------------+
|                           Cloudflare Zero Trust Edge                              |
|  - Access Identity Gatekeeper (Google/GitHub SSO)                                 |
|  - Encrypted Cloudflare Tunnel (`cloudflared`)                                    |
+-----------------------------------------------------------------------------------+
                                         |
                              Outbound Encrypted Tunnel
                                         v
+-----------------------------------------------------------------------------------+
|                    Local Workstation / Private Compute Host                       |
|  - Uvicorn / FastAPI Workspace Server (`127.0.0.1:8000`)                          |
|  - ATHENA Quantitative Research Engine & Director FSM                             |
|  - Local Parquet Datasets & Artifact Storage (`artifacts/`)                       |
+-----------------------------------------------------------------------------------+
```

---

## 15. Deployment Blockers

* **BLOCKERS:** **NONE**. The codebase contains zero architectural blockers for private personal deployment.
* **HIGH RISK:** Exposing raw HTTP port directly to the public internet without Cloudflare Tunnel or reverse proxy TLS authentication.
* **MEDIUM RISK:** Dataset disk space exhaustion if deployed on a small cloud VM ($<20\text{GB}$).
* **LOW RISK:** Open CORS configuration (`allow_origins=["*"]`) in `app.py` should be locked down to the owner's domain.
* **READY:** Core codebase, research engine, workspace REST server, knowledge graph visualizer, and state persistence engines.

---

## 16. Pre-Deployment Checklist

1. [ ] Confirm local Python 3.14+ environment is clean and dependencies are installed (`pip install -e .[dev]`).
2. [ ] Verify all 343 unit and integration tests pass (`python -m pytest`).
3. [ ] Confirm `artifacts/` directory structure exists.
4. [ ] Install Cloudflare Tunnel agent (`cloudflared`) on compute host.
5. [ ] Authenticate `cloudflared` with Cloudflare Zero Trust account.
6. [ ] Create Cloudflare Tunnel pointing to `http://127.0.0.1:8000`.
7. [ ] Configure Cloudflare Access application rule restricting access to owner email address.
8. [ ] Set environment variables if required (`OPENAI_API_KEY`).
9. [ ] Restrict CORS origins in `src/athena/workspace/server/app.py` if binding to public host.
10. [ ] Set up automated backup script for `artifacts/` directory.

---

## 17. Post-Deployment Verification Checklist

1. [ ] Launch ATHENA Workspace: `athena workspace start --host 127.0.0.1 --port 8000`.
2. [ ] Access workspace via Cloudflare Tunnel URL in browser.
3. [ ] Authenticate through Cloudflare Access SSO prompt.
4. [ ] Verify Dashboard metrics load successfully.
5. [ ] Verify Knowledge Graph Explorer loads at `/graph`.
6. [ ] Verify WebSocket status indicator is green (`wsClient` connected over `wss://`).
7. [ ] Run a test research campaign to verify background execution.
8. [ ] Confirm artifacts and campaign state persist across server restart.
9. [ ] Test mobile viewport access on mobile browser.
10. [ ] Verify unauthorized browser sessions are blocked by Cloudflare Access.

---

## 18. Final Recommendation & Verdict

**DEPLOYMENT READINESS VERDICT: APPROVED FOR PRIVATE PERSONAL DEPLOYMENT**

ATHENA is fully ready for private personal deployment using **Option D (Local Workstation / Private Compute Host behind Cloudflare Tunnel & Access)**. This setup provides enterprise-grade zero-trust identity security, HTTPS encryption, and remote browser access while leveraging local hardware for high-performance quantitative computation at zero hosting cost.
