# ATHENA Deep-Dive: Architecture Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Operator & Quantitative Researcher)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. System Architecture Overview

ATHENA is an event-driven, columnar quantitative research laboratory structured in seven decoupled operational layers:

```mermaid
flowchart TD
    subgraph UI_Layer ["1. Presentation & API Layer"]
        FastAPI["FastAPI App (src/athena/workspace/server/app.py)"]
        SPA["Vanilla JS SPA (src/athena/workspace/static/)"]
        SecurityMW["Zero Trust Security Middleware (ENG-32)"]
    end

    subgraph Governance_Layer ["2. Governance & Guidance Layer"]
        Director["Autonomous Research Director (ENG-20)"]
        Scientist["AI Research Scientist (ENG-19)"]
        KnowledgeGraph["Research Knowledge Graph (ENG-18)"]
        ApprovalGate{{"Human Approval Gate"}}
    end

    subgraph Orchestration_Layer ["3. Orchestration & Campaign Layer"]
        CampaignEngine["Campaign Engine (ENG-17)"]
        SweepEngine["Sweep Orchestrator (ENG-11)"]
        Ledger[("Campaign Audit Ledger")]
    end

    subgraph Core_Execution ["4. Research Pipeline Core (runner.py)"]
        PipelineRunner["PipelineRunner"]
        Cleaner["DataCleaner & Loader (Level 2)"]
        FeaturePipe["FeaturePipeline (Level 4, Zero Leakage)"]
        StrategyEngine["Strategy Signal Generator (Level 4)"]
        Simulator["Execution Simulator (Level 5)"]
        Validator["Statistical Validator (Level 6)"]
    end

    subgraph Data_Storage ["5. Data & Storage Layer"]
        DatasetService["Dataset Service (Level 3)"]
        StorageRepo["StorageRepository (Level 7)"]
        ParquetStore[("Local NVMe Parquet Store")]
    end

    SPA -->|HTTP / WebSocket| SecurityMW
    SecurityMW --> FastAPI
    FastAPI --> Director
    FastAPI --> CampaignEngine
    FastAPI --> PipelineRunner
    FastAPI --> DatasetService

    Director <--> Scientist
    Scientist --> KnowledgeGraph
    Director --> ApprovalGate
    ApprovalGate -->|Sign-Off Token| CampaignEngine

    CampaignEngine --> PipelineRunner
    SweepEngine --> PipelineRunner
    CampaignEngine <--> Ledger

    PipelineRunner --> Cleaner
    Cleaner --> FeaturePipe
    FeaturePipe --> StrategyEngine
    StrategyEngine --> Simulator
    Simulator --> Validator

    Cleaner <--> DatasetService
    DatasetService <--> ParquetStore
    Validator --> StorageRepo
    Simulator --> StorageRepo
    StorageRepo --> KnowledgeGraph
```

---

## 2. Component Layer Responsibilities

### Layer 1: Presentation & Ingress
- **FastAPI Application (`athena.workspace.server.app`)**: Provides modular REST endpoints and WebSocket channels for telemetry, experiment triggering, and real-time execution streaming.
- **Zero Trust Security Middleware (`athena.workspace.server.middleware.security`)**:
  - Distinguishes `LOCAL_HOST` (loopback `127.0.0.1`) from `REMOTE_TUNNEL` (Cloudflare Tunnel).
  - Validates Cloudflare Access user emails (`Cf-Access-Authenticated-User-Email`).
  - Enforces timing-safe shared secret verification via `hmac.compare_digest`.
  - Implements bounded in-memory Token Bucket rate limiting (2,000 keys max, LRU/TTL eviction, Tier 0 to Tier 5).

### Layer 2: Governance & Guidance
- **Autonomous Research Director (`athena.director`)**: Finite state machine evaluating Expected Value of Research (EVR), managing compute budgets, and holding execution until human approval tokens are granted.
- **AI Research Scientist (`athena.scientist`)**: Evidence-grounded reasoning engine providing zero-hallucination answers backed strictly by empirical experiment records.
- **Research Knowledge Graph (`athena.knowledge`)**: Deterministic directed graph storing findings, hypotheses, and contradictions as long-term institutional memory.

### Layer 3: Orchestration & Campaign Management
- **Campaign Engine (`athena.campaign`)**: Manages multi-trial research initiatives, Bayesian evidence accumulation, and audit ledgers.
- **Multi-Experiment Orchestrator (`athena.orchestration`)**: Executes hyperparameter optimization sweeps (ENG-11) with trial quotas and checkpoint resume.

### Layer 4: Core Pipeline Execution (`athena.runner.PipelineRunner`)
- Orchestrates the atomic 7-stage research lifecycle:
  1. Config validation
  2. Data ingestion and cleaning
  3. Causal feature engineering
  4. Strategy signal generation
  5. Simulation with realistic drag
  6. Statistical falsification
  7. Artifact storage and report synthesis

### Layer 5: Data & Storage
- **Data Management Layer (`athena.data` & `athena.datasets`)**: Validates timestamp monotonicity, computes health scores, converts CSVs to columnar Parquet, and fingerprints assets with SHA-256.
- **Storage Repository (`athena.storage`)**: Manages experiment output bundles, verifying checksums and generating tearsheets.

---

## 3. Event-Driven Architecture & Decoupling

ATHENA utilizes an in-memory `EventBus` (`athena.core.events`) to publish lifecycle events:
- `EXPERIMENT_STARTED`
- `STAGE_PROGRESS` (Data, Features, Strategy, Sim, Validation)
- `EXPERIMENT_COMPLETED`
- `EXPERIMENT_FAILED`
- `CAMPAIGN_STATE_CHANGED`

This decoupling ensures that:
- The UI receives real-time WebSocket progress updates without polling.
- The `PipelineRunner` remains completely ignorant of HTTP or WebSocket protocols.
- The Knowledge Graph can update its node registry asynchronously.

---

## 4. Deployment Architecture

```mermaid
flowchart LR
    subgraph Client_Access ["Client Ingress Options"]
        LocalBrowser["Local Browser (Operator)"]
        RemoteBrowser["Remote Browser (Secure Laptop)"]
    end

    subgraph Security_Boundary ["Cloudflare Zero Trust Edge"]
        CFAccess["Cloudflare Access (SSO / MFA)"]
        Tunnel["Cloudflare Tunnel (cloudflared)"]
    end

    subgraph Private_Host ["Private Research Workstation (D:\\Athena)"]
        Loopback["127.0.0.1:8000 (Uvicorn Server)"]
        Venv["Python 3.12 (.venv312)"]
        NVMe[("D:\\ Drive NVMe Storage")]
        Service["Windows Task Scheduler (ATHENA_Workspace_Server)"]
    end

    LocalBrowser -->|Direct Loopback| Loopback
    RemoteBrowser -->|HTTPS| CFAccess
    CFAccess --> Tunnel
    Tunnel -->|Encrypted Wire| Loopback
    Loopback --> Venv
    Venv --> NVMe
    Service -.->|Supervises| Loopback
```

### Supported Hardware & Host Invariants
- **Host OS**: Windows 11 Pro / Windows Server 2022.
- **Loopback Invariant**: Uvicorn is bound strictly to `127.0.0.1:8000`. It NEVER listens on public IP addresses (`0.0.0.0`).
- **Disk Isolation**: All intensive read/write operations execute on high-speed NVMe storage (`D:\Athena`).
- **Offline Integrity**: Strategy research operates completely offline without broker connectivity.
