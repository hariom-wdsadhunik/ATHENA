# Chapter 14: Autonomous Research Director Subsystem

## 1. Purpose

### Problem Solved
Running large-scale quantitative research campaigns requires managing state transitions, system health monitoring, compute resource allocation under tight memory/CPU constraints, and enforcing human safety sign-offs.

The **Autonomous Research Director Subsystem** (`src/athena/director/`) acts as the top-level operational coordinator. It manages a **7-State Finite State Machine (FSM)**, a 0/1 Knapsack compute budgeter, system health auditing, and mandatory human approval gates.

---

## 2. Architecture & 7-State FSM (`src/athena/director/fsm.py`)

```
               ┌──────────────┐
               │     IDLE     │
               └──────┬───────┘
                      │ start_campaign()
                      ▼
               ┌──────────────┐
               │  MONITORING  │
               └──────┬───────┘
                      │ audit_ok
                      ▼
               ┌──────────────┐
               │ PRIORITIZING │
               └──────┬───────┘
                      │ select_candidates
                      ▼
               ┌──────────────┐
               │  BUDGETING   │
               └──────┬───────┘
                      │ allocate_compute
                      ▼
               ┌──────────────┐
              ┌┤  EXECUTING   │
   resume()   │└──────┬───────┘
     ┌──┐     │       │ approval_required
     │  │     │       ▼
   ┌─┴──┴─────┴┐ ┌──────────────┐
   │  PAUSED   │ │ GATE_WAITING │
   └───────────┘ └──────┬───────┘
                        │ human_approve
                        ▼
                 [ EXECUTING ]
```

---

## 3. Subsystem Modules (`src/athena/director/`)

1. **`fsm.py`**: `DirectorStateMachine` tracking states: `IDLE`, `MONITORING`, `PRIORITIZING`, `BUDGETING`, `EXECUTING`, `PAUSED`, `GATE_WAITING`.
2. **`monitor.py`**: `SystemMonitorEngine` tracking CPU, RAM, disk space, and active threads.
3. **`prioritizer.py`**: `ResearchPrioritizer` ranking research objectives by EVOI and alpha potential.
4. **`budgeter.py`**: `ComputeBudgeter` using dynamic programming to solve the 0/1 Knapsack problem for compute allocation.
5. **`scheduler.py`**: `DirectorScheduler` managing pause, resume, and execution loops.
6. **`competing.py`**: `CompetingHypothesisManager` managing active hypotheses and pruning sub-optimal branches.
7. **`roadmap.py`**: `RoadmapGenerator` producing visual research roadmaps in Markdown format.
8. **`gate.py`**: `HumanApprovalGate` enforcing human sign-offs for high-risk actions.
9. **`facade.py`**: `AutonomousResearchDirectorFacade` master entry point.

---

## 4. Compute Budgeter: 0/1 Knapsack (`src/athena/director/budgeter.py`)

Allocates $N$ candidate research jobs to finite compute capacity $C$ to maximize expected information gain $V$:

$$\max \sum_{i=1}^{N} v_i x_i \quad \text{s.t.} \quad \sum_{i=1}^{N} c_i x_i \le C, \quad x_i \in \{0, 1\}$$

---

## 5. Human Approval Gate (`src/athena/director/gate.py`)

Enforces human sign-off for critical actions:
```python
class HumanApprovalGate:
    """Enforces human sign-off for high-risk operations."""
    
    def request_approval(self, action: str, description: str) -> ApprovalRequest:
        # 1. Create request with unique token
        # 2. Transition FSM to GATE_WAITING
        # 3. Emit WebSocket event "approval_required"
        # 4. Block execution until human sign-off token is submitted
```

---

## 6. Sequence Diagram: Director Cycle Execution

```mermaid
sequenceDiagram
    autonumber
    participant UI as Workspace UI / Client
    participant Dir as DirectorFacade
    participant FSM as DirectorStateMachine
    participant Mon as SystemMonitor
    participant Budg as ComputeBudgeter
    participant Gate as HumanApprovalGate

    UI->>Dir: run_lifecycle_cycle()
    Dir->>FSM: transition_to("MONITORING")
    Dir->>Mon: audit_system_health()
    Mon-->>Dir: Health OK (RAM < 80%)
    Dir->>FSM: transition_to("BUDGETING")
    Dir->>Budg: allocate_budget(candidates, capacity=8)
    Budg-->>Dir: Selected Candidate Jobs
    Dir->>FSM: transition_to("GATE_WAITING")
    Dir->>Gate: request_approval("Execute Campaign")
    Gate-->>UI: WebSocket Event ("approval_required")
    UI->>Gate: approve(token)
    Gate->>FSM: transition_to("EXECUTING")
    Dir-->>UI: Campaign Execution Started
```

---

## 7. Knowledge Check (10 Questions)

1. Name the 7 states of the Director Finite State Machine.
2. What algorithm is used by `ComputeBudgeter` to allocate compute resources?
3. How does `HumanApprovalGate` enforce safety during campaign execution?
4. What system health metrics are audited by `SystemMonitorEngine`?
5. What happens if CPU or RAM usage exceeds threshold limits during monitoring?
6. Which module generates visual Markdown research roadmaps?
7. What state does the FSM transition to when awaiting human sign-off?
8. How are sub-optimal hypothesis branches pruned in `CompetingHypothesisManager`?
9. What master facade coordinates all Director subsystems?
10. Which REST endpoint returns the current FSM state to the SPA header badge?

---

## 8. Practical Exercises

### Exercise 14.1: Run Director Unit Tests
Run `python -m pytest tests/unit/test_director.py` to verify FSM transitions, knapsack budget allocation, system monitoring, and human gate lifecycles.
