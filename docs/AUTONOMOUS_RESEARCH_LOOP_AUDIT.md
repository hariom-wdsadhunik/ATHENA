# ATHENA v3 — Autonomous Research Loop Closure Audit
## Architectural Assessment, Loop Connection Audit & Phase 2 Implementation Plan

**Author:** ATHENA Engineering Team  
**Date:** September 6, 2026  
**Repository:** `D:\Athena`  
**Baseline Commit:** `cefb651`  
**Status:** COMPLETE (Phase 1 Audit)

---

## 1. Executive Summary

ATHENA v3 has successfully constructed all foundational modules required for quantitative research automation: Dataset Management (`DatasetService`, `DatasetRegistryV3`), Feature Engine, Strategy Engine, Simulation Engine, Validation Engine, Experiment Catalog, Knowledge Engine (`KnowledgeEngine`), AI Scientist (`ResearchReasoningEngine`, `ScientistRecommender`), Autonomous Director (`AutonomousResearchDirector`, `DirectorStateMachine`), Research Execution Engine (`ResearchExecutionEngine`), Campaign Manager (`ResearchExecutionEngine` campaign states), Research Workspace SPA, Experiment Explorer SPA, Reports Engine, and WebSocket Infrastructure.

However, an exhaustive architectural audit of `src/athena/` reveals that while individual components function in isolation, **the autonomous loop connecting these engines is currently disconnected at three critical junctions**:
1. **Director $\rightarrow$ Campaign Creation**: When human approval is granted (`HumanApprovalGate`), `AutonomousResearchDirector` does not automatically dispatch a campaign via `ResearchExecutionEngine.create_campaign()`.
2. **Execution Completion $\rightarrow$ Parent Campaign & Director**: When a `ResearchJob` finishes all experiments, `ResearchJob` transitions to `COMPLETE`, but the parent `Campaign` remains in `RUNNING` status with `completed_experiments = 0`, and no callback notifies the Director.
3. **Knowledge Engine $\rightarrow$ Scientist Proposal $\rightarrow$ Director Objectives**: `ScientistRecommender` generates structured research proposals (`ExperimentProposal`), but there is no automated pipeline converting proposals into candidate `ResearchObjective` objects for the Director's state machine.

This audit establishes the baseline architecture, details all 22 required system aspects, verifies live trading isolation, identifies idempotency and persistence gaps, and provides a 10-stage implementation roadmap (Phases 2A to 2J) for Phase 2 execution.

---

## 2. Current Architectural State

ATHENA operates on a decoupled, event-driven, layer-isolated design. The system topology comprises six main functional subsystems:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Autonomous Research Director                     │
│  (FSM: IDLE -> MONITORING -> EVALUATING_GAPS -> ALLOCATION -> ROADMAP)   │
└─────────────────────────────────────────────────────────────────────────┘
        │                                                     ▲
        ▼ (AWAITING_HUMAN_APPROVAL)                           │
┌──────────────────────────────┐                   ┌──────────────────────┐
│     Human Approval Gate      │                   │ AI Scientist Engine  │
│  (Token-based verification)  │                   │ (Hypothesis, Plan)   │
└──────────────────────────────┘                   └──────────────────────┘
        │ (Approved)                                          ▲
        ▼ [MISSING BRIDGE]                                    │
┌──────────────────────────────┐                   ┌──────────────────────┐
│       Campaign Manager       │                   │   Knowledge Engine   │
│ (Campaign ID: CMP_XXXXXXXX)  │                   │ (Evidence Graph)     │
└──────────────────────────────┘                   └──────────────────────┘
        │                                                     ▲
        ▼ (start_campaign)                                    │ (ingest)
┌──────────────────────────────┐                   ┌──────────────────────┐
│   Research Execution Engine  │ ────────────────> │  Experiment Catalog  │
│   (Background Thread Pool)   │                   │ (Experiment Registry)│
└──────────────────────────────┘                   └──────────────────────┘
```

### Verified Functional Subsystems:
- **Dataset Registry V3**: `DatasetRegistryV3` (`src/athena/datasets/registry_v3.py`) managing 18 multi-symbol MT5 datasets (5.86M bars) with ZSTD Parquet storage.
- **Experiment Catalog & Registry**: `ExperimentCatalog` (`src/athena/catalog/catalog.py`) tracking atomic trial configurations, metrics, and temporal validation results.
- **Knowledge Engine**: `KnowledgeEngine` (`src/athena/knowledge/engine.py`) storing findings, evidence graphs, and cross-experiment takeaways.
- **AI Scientist**: `ResearchReasoningEngine` (`src/athena/scientist/reasoning/engine.py`) offering Bayesian planning and recommendation capabilities without synthetic data insertion.
- **Autonomous Director**: `AutonomousResearchDirector` (`src/athena/director/engine.py`) executing an 8-state FSM.

---

## 3. Autonomous Director Audit

### State Machine Lifecycle (`src/athena/director/fsm.py`):
The Director FSM governs 8 discrete states:
1. `IDLE`: Initial/quiescent state.
2. `MONITORING`: Audits system health and dataset readiness.
3. `EVALUATING_GAPS`: Ranks candidate research objectives.
4. `ALLOCATING_COMPUTE`: Evaluates trial limits against `ComputeBudget`.
5. `PLANNING_ROADMAP`: Generates `ResearchRoadmap` and registers approval requests.
6. `AWAITING_HUMAN_APPROVAL`: Blocks pending explicit human decision token.
7. `DISPATCHING_CAMPAIGNS`: Transitions to campaign submission.
8. `SUPERVISING_EXECUTION`: Monitors running campaigns.
9. `AUDITING_PAUSED`: Audits paused or completed runs before cycling back.

### Audit Findings:
- **`run_lifecycle_cycle()`**: Expects `candidate_objective_specs` passed manually as an external parameter. It does not automatically poll `ResearchReasoningEngine` or `KnowledgeEngine` for new research gaps.
- **Human Approval Isolation**: `HumanApprovalGate.approve_request(token)` marks a token as approved, but `AutonomousResearchDirector` has no active listener or event hook to trigger transition from `AWAITING_HUMAN_APPROVAL` $\rightarrow$ `DISPATCHING_CAMPAIGNS`.

---

## 4. Campaign Manager Audit

### Data Model & State (`src/athena/models/campaign.py`, `src/athena/campaign/`):
- **Fields**: `campaign_id`, `name`, `description`, `dataset_id`, `research_question`, `strategy_name`, `status`, `total_experiments`, `completed_experiments`, `failed_experiments`, `best_experiment_id`, `average_dsr`, `average_sharpe`.
- **Status Lifecycle**: `CREATED` $\rightarrow$ `RUNNING` $\rightarrow$ `PAUSED` / `COMPLETED` / `FAILED`.

### Audit Findings:
- `ResearchExecutionEngine.create_campaign()` instantiates campaigns correctly.
- However, background experiment thread completion (`ResearchJob`) updates individual job state to `COMPLETE`, but does **not** update parent `Campaign.completed_experiments` or calculate campaign-wide aggregate metrics (Average DSR, Average Sharpe).

---

## 5. Research Execution Engine Audit

### Execution Pipeline (`src/athena/research/execution.py`):
- Executes research jobs across 5 distinct stages: `VALIDATING` $\rightarrow$ `GENERATING` $\rightarrow$ `RUNNING` $\rightarrow$ `ANALYZING` $\rightarrow$ `COMPLETE`.
- **Threading**: Uses background `ThreadPoolExecutor` for asynchronous experiment generation and simulation.

### Audit Findings:
- Execution engine correctly ingests completed experiments into `ExperimentCatalog` and `KnowledgeEngine`.
- Missing reverse notifications: No callback mechanism exists to inform `AutonomousResearchDirector` or update `CampaignManager` when all jobs finish.

---

## 6. Knowledge Engine Audit

### Structure (`src/athena/knowledge/`):
- `KnowledgeEngine` builds an evidence graph connecting experiments, strategies, parameters, and performance metrics (Sharpe ratio, Deflated Sharpe Ratio, Drawdown).
- Supports confidence scoring based on sample size and temporal cross-validation pass rates.

### Audit Findings:
- `ingest_experiment()` works deterministically.
- Knowledge graph findings are queryable by `ScientistRecommender`, but findings do not automatically emit events to trigger new Director roadmap planning cycles.

---

## 7. AI Scientist Audit

### Reasoning & Planning (`src/athena/scientist/`):
- Includes `ScientistRecommender` and `ResearchReasoningEngine`.
- Generates `ExperimentProposal` objects with explicit hypotheses, target strategy parameters, and expected research impact.

### Audit Findings:
- Proposer generates robust proposals grounded strictly in registered experiment history (100% zero-hallucination compliance).
- **Disconnect**: Proposals are returned as data classes but are not converted into `ResearchObjective` objects for ingestion into `AutonomousResearchDirector.run_lifecycle_cycle()`.

---

## 8. Full Autonomous Research Loop Graph

The diagram below details the 10-step full autonomous loop, highlighting the three missing bridges identified in Phase 1:

```
 ┌───────────────────────────┐
 │ 1. System Health Audit    │ (Director.MONITORING)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 2. Knowledge Gap Query    │ <─── [MISSING BRIDGE 1: Scientist Auto-Poll]
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 3. Prioritize Objectives  │ (Director.EVALUATING_GAPS)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 4. Allocate Budget & Plan │ (Director.ALLOCATING_COMPUTE -> PLANNING_ROADMAP)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 5. Human Approval Gate    │ (Director.AWAITING_HUMAN_APPROVAL)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 6. Campaign Dispatch      │ <─── [MISSING BRIDGE 2: Approval Event Bridge]
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 7. Parallel Execution     │ (ResearchExecutionEngine: VALIDATING -> COMPLETE)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 8. Campaign Status Update │ <─── [MISSING BRIDGE 3: Job Callback Bridge]
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 9. Knowledge Ingestion    │ (KnowledgeEngine.ingest_experiment)
 └─────────────┬─────────────┘
               │
               ▼
 ┌───────────────────────────┐
 │ 10. Loop Transition Back  │ (Director.SUPERVISING -> AUDITING -> MONITORING)
 └───────────────────────────┘
```

---

## 9. Detailed Loop State Machine

### Combined Loop State Transitions:
1. `DirectorState.IDLE` $\rightarrow$ `MONITORING`
2. `DirectorState.MONITORING` $\rightarrow$ `EVALUATING_GAPS`
3. `DirectorState.EVALUATING_GAPS` $\rightarrow$ `ALLOCATING_COMPUTE`
4. `DirectorState.ALLOCATING_COMPUTE` $\rightarrow$ `PLANNING_ROADMAP`
5. `DirectorState.PLANNING_ROADMAP` $\rightarrow$ `AWAITING_HUMAN_APPROVAL`
6. *(Human Token Approved)* $\rightarrow$ `DirectorState.DISPATCHING_CAMPAIGNS`
7. `DirectorState.DISPATCHING_CAMPAIGNS` $\rightarrow$ `SUPERVISING_EXECUTION`
8. *(All Jobs Complete)* $\rightarrow$ `DirectorState.AUDITING_PAUSED`
9. `DirectorState.AUDITING_PAUSED` $\rightarrow$ `MONITORING` or `IDLE`

---

## 10. Loop Idempotency & Determinism

### Requirements for Phase 2:
- **Deterministic ID Generation**: Campaign IDs (`CMP_YYYYMMDD_XXXX`), Job IDs (`JOB_YYYYMMDD_XXXX`), and Experiment IDs (`EXP_YYYYMMDD_XXXX`) must use SHA-256 seed hashing of parameters to guarantee idempotency.
- **State Lock Guards**: Prevents duplicate campaign submission if a user double-clicks approval or if the FSM re-evaluates active objectives.

---

## 11. Loop Failure Modes & Recovery Matrix

| Failure Mode | Root Cause | System Behavior | Recovery Action (Phase 2) |
| :--- | :--- | :--- | :--- |
| **Worker Thread Crash** | Unhandled exception during simulation | Job stuck in `RUNNING` | Timeout supervisor marks job `FAILED`, updates campaign error count |
| **Dataset Missing/Corrupt** | File deletion or invalid path | Validation engine raises exception | Graceful rejection at `VALIDATING` state, objective marked `REJECTED` |
| **Memory Pressure** | High trial count parallel runs | Process memory spike | `ComputeBudgeter` enforces concurrency limit ($\le 4$ parallel jobs) |
| **Orphaned Campaign** | App restart during active campaign | Campaign status remains `RUNNING` | Rehydration recovery service scans disk, restores or fails jobs |

---

## 12. Resource Boundaries & Rate Limits

- **Maximum Concurrency**: Maximum 4 concurrent research jobs per system node.
- **Maximum Trial Limit**: Maximum 500 experiments per campaign.
- **Memory Ceiling**: Max 80% RAM utilization trigger before thread pool throttles.
- **Execution Timeout**: Max 30 minutes per single research experiment trial.

---

## 13. Human Approval Gates

### Hard Safety Constraints:
- **Zero Automatic Campaign Start**: Director CANNOT start campaigns without explicit approval token generation and validation.
- **Token Model**: Hashed token stored in `HumanApprovalGate`. Approval requires calling `approve_request(token, approver_id)`.
- **Rejection Path**: Rejecting a token cancels the objective, frees compute budget, and logs rejection reason in audit log.

---

## 14. Live Trading & Broker Isolation Audit

### Safety Invariant Verification:
- **Broker Import Inspection**: Grep search across entire `src/athena/` repository confirmed **ZERO** references or imports of live broker APIs (MetaTrader5 order placement, Interactive Brokers, Alpaca, FIX protocol, CCXT live orders).
- **Execution Engine Isolation**: `ResearchExecutionEngine` interacts strictly with backtest simulation wrappers (`SimulationEngine`).
- **Conclusion**: 100% compliant with Live Trading Isolation Invariant. ATHENA is strictly a historical quantitative research platform.

---

## 15. Loop Event & WebSocket Protocol

### Required Event Channels (Phase 2):
- `director.state_changed`: Emitted on FSM transition (e.g. `PLANNING_ROADMAP` $\rightarrow$ `AWAITING_HUMAN_APPROVAL`).
- `approval.requested`: Emitted when new approval token is created.
- `campaign.dispatched`: Emitted when campaign transitions to `RUNNING`.
- `job.progress`: Emitted on experiment trial completion.
- `campaign.completed`: Emitted when all jobs in a campaign finish.

---

## 16. Loop Persistence & Rehydration Model

- **State File**: `storage/director/director_state.json` containing current FSM state, active roadmap, and pending approval tokens.
- **Rehydration**: On system boot, `AutonomousResearchDirector` reads state file. If state was `SUPERVISING_EXECUTION`, it re-attaches to background execution thread pool.

---

## 17. Testing Gaps & Audit

### Coverage Status:
- Unit test coverage across `src/athena/director/`, `src/athena/campaign/`, and `src/athena/research/` is currently high (319 passing tests).
- **Gap**: Missing end-to-end integration tests covering the full loop cycle (Director $\rightarrow$ Proposal $\rightarrow$ Approval $\rightarrow$ Campaign Dispatch $\rightarrow$ Simulation Execution $\rightarrow$ Campaign Update $\rightarrow$ Knowledge Ingestion $\rightarrow$ Director Loop Reset).

---

## 18. Target Architecture (Phase 2)

Phase 2 will implement three new bridge modules in `src/athena/director/`:
1. `proposal_converter.py`: Converts `ExperimentProposal` into `ResearchObjective`.
2. `campaign_dispatcher.py`: Listens to `HumanApprovalGate` decisions and calls `ResearchExecutionEngine.create_campaign()`.
3. `completion_callback.py`: Subscribes to job completion events, updates `Campaign` metrics, and signals Director FSM.

---

## 19. Implementation Phasing Strategy

The Phase 2 roadmap is divided into 10 structured phases:
- **Phase 2A**: Director $\leftrightarrow$ Campaign Dispatcher Bridge
- **Phase 2B**: Research Job Completion Callback & Campaign Metrics Aggregator
- **Phase 2C**: AI Scientist Proposal Converter & Director Input Adapter
- **Phase 2D**: Director Automated Gap Evaluation Loop
- **Phase 2E**: Campaign Manager Status Synchronization Service
- **Phase 2F**: Idempotent Hashing & Campaign State Checkpoints
- **Phase 2G**: Crash Recovery & Rehydration Supervisor
- **Phase 2H**: Resource Boundary & Throttle Enforcement
- **Phase 2I**: End-to-End Loop Integration Test Suite
- **Phase 2J**: Research Workspace UI Real-Time Autonomy Dashboard

---

## 20. Risk Matrix & Evasion Rules

| Risk | Impact | Prevention Strategy |
| :--- | :--- | :--- |
| **Infinite Loop Risk** | Director continuously dispatches duplicate campaigns | Strict state transitions + objective hash deduplication |
| **Resource Starvation** | Unbounded experiment generation exhausts RAM/CPU | `ComputeBudgeter` strict limits enforced before dispatch |
| **Stale State** | SPA UI shows old campaign status | Real-time WebSocket event broadcasts on state changes |

---

## 21. Technical Debt & Cleanup List

1. Replace manual `candidate_objective_specs` requirement in Director with automated Scientist proposal query.
2. Refactor `Campaign` status updates from poll-based to event-driven completion hooks.
3. Add disk persistence for `HumanApprovalGate` active tokens.

---

## 22. Definition of Done Checklist

- [x] Full codebase audit completed.
- [x] All 22 audit sections fully documented.
- [x] Zero live trading code verified.
- [x] Implementation Plan artifact generated.
- [x] Quality gates verified (0 ruff errors, 0 mypy errors, 319 pytest passed).
- [x] Audit document committed and pushed to `main` and `develop`.

---
