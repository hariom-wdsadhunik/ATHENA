# Chapter 2: System Architecture

## 1. Purpose

### Problem Solved
Large quantitative research frameworks easily turn into fragile "spaghetti code" when data models, feature transformers, backtesters, and reporting scripts become tightly coupled. 

ATHENA solves this by enforcing a **strict layered architecture** with explicit unidirectional dependencies, monadic result wrappers, and standardized interface contracts.

### Architectural Blueprint
```
+-----------------------------------------------------------------------------------+
|                            ATHENA LAYERED ARCHITECTURE                            |
|                                                                                   |
| [Layer 5: Presentation & API]   Workspace SPA UI  |  FastAPI REST  | WebSocket    |
|                                         │                 │               │       |
| [Layer 4: Orchestration & AI]   Autonomous Director | AI Scientist | Campaigns|
|                                         │                 │               │       |
| [Layer 3: Core Research Engines] Knowledge Engine | Intelligence | Catalog Registry|
|                                         │                 │               │       |
| [Layer 2: Quantitative Kernel]  Strategy SDK | Simulator | Validation (CPCV/WF)|
|                                         │                 │               │       |
| [Layer 1: Data & Features]      Dataset Platform  | Feature Engineering Pipeline |
|                                         │                 │               │       |
| [Layer 0: Core Infrastructure]  Immutable Types | Monadic Result | Exception Hierarchy|
+-----------------------------------------------------------------------------------+
```

---

## 2. Layer Definitions & Component Breakdown

### Layer 0: Core Infrastructure (`src/athena/core/`)
- `types.py`: Fundamental domain enumerations (`Timeframe`, `TradeSide`, `BarField`).
- `result.py`: Monadic `Result[T, E]` type enforcing safe error handling without throwing exceptions across subsystem boundaries.
- `exceptions.py`: Standardized exception hierarchy (`AthenaError`, `DatasetError`, `FeatureError`, `StrategyExecutionError`).
- `registry.py`: Extensible component registry pattern for strategy and transformer discovery.

### Layer 1: Data & Features (`src/athena/datasets/`, `src/athena/features/`)
- `DatasetService`: Exclusive gateway for market data ingestion, validation, fingerprinting, and Parquet storage.
- `FeaturePipeline`: Modular transformer chain (`RSI`, `ATR`, `Volatility`, `FracDiff`) with data leakage auditing.

### Layer 2: Quantitative Kernel (`src/athena/strategy/`, `src/athena/simulation/`, `src/athena/validation/`)
- `StrategySDK`: Signal generation engine producing normalized weights $[-1.0, +1.0]$.
- `SimulationEngine`: Vectorized backtester accounting for linear drag slippage, spread, and commissions.
- `ValidationEngine`: CPCV, Walk-Forward, Monte Carlo, DSR, PSR, and PBO statistical evaluation.

### Layer 3: Core Research Engines (`src/athena/catalog/`, `src/athena/intelligence/`, `src/athena/knowledge/`)
- `ExperimentRegistry`: Persistent catalog with deduplication and Pareto frontier ranking.
- `KnowledgeEngine`: Automated finding extraction, Bayesian evidence updating, and contradiction graph analysis.

### Layer 4: Orchestration & AI (`src/athena/scientist/`, `src/athena/director/`, `src/athena/campaign/`)
- `AI Research Scientist`: Expected Value of Information (EVOI) research planner and proposal generator.
- `Autonomous Research Director`: 7-State FSM coordinator with compute budget allocation and human gate.

### Layer 5: Presentation & Workspace API (`src/athena/workspace/`)
- `FastAPI REST API`: 20+ OpenAPI endpoints exposing dataset management, catalog query, and intelligence.
- `WebSocket System`: Live event bus broadcasting real-time progress.
- `Vanilla ES Module SPA UI`: Interactive desktop-first quantitative research workspace.

---

## 3. Monadic Result Pattern (`src/athena/core/result.py`)

Instead of throwing unhandled exceptions, internal functions return a monadic `Result[T, E]`:
```python
from typing import Generic, TypeVar

T = TypeVar("T")
E = TypeVar("E", bound=Exception)

class Result(Generic[T, E]):
    """Monadic container holding either a Success value or an Error exception."""
    
    def __init__(self, value: T | None = None, error: E | None = None) -> None:
        self._value = value
        self._error = error
        
    @property
    def is_ok(self) -> bool:
        return self._error is None

    def unwrap(self) -> T:
        if self._error:
            raise self._error
        assert self._value is not None
        return self._value
```

---

## 4. Sequence Diagram: Layer Interaction Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Layer 5: Workspace UI
    participant Director as Layer 4: Director FSM
    participant Orch as Layer 3: Orchestrator
    participant Kern as Layer 2: Quant Kernel
    participant Data as Layer 1: Data & Features
    participant Core as Layer 0: Monadic Result

    UI->>Director: Trigger Research Cycle
    Director->>Orch: execute_experiment(config)
    Orch->>Data: import_dataset("EURUSD")
    Data-->>Orch: Result.Ok(PyArrow Table)
    Orch->>Kern: simulate_and_validate(table)
    Kern-->>Orch: Result.Ok(ExperimentResult)
    Orch->>Director: Return Results & Update State
    Director-->>UI: WebSocket Event ("cycle_complete")
```

---

## 5. Dependency Topology

```mermaid
flowchart TD
    L5[Layer 5: Workspace REST / UI] --> L4[Layer 4: Director & Scientist]
    L4 --> L3[Layer 3: Catalog & Knowledge]
    L3 --> L2[Layer 2: Quant Kernel]
    L2 --> L1[Layer 1: Datasets & Features]
    L1 --> L0[Layer 0: Core Infrastructure]
```

---

## 6. How to Extend System Architecture
1. **Adding a New Subsystem**: Place code in a new subpackage under `src/athena/` (e.g. `src/athena/execution/`).
2. **Registering Types**: Export public models in `__init__.py`.
3. **Layer Isolation**: Ensure lower layers (e.g., Layer 1 `datasets`) never import from higher layers (e.g., Layer 4 `director`).

---

## 7. Knowledge Check (10 Questions)

1. Name the 6 architectural layers of ATHENA.
2. What problem does the Monadic `Result[T, E]` pattern solve?
3. Which layer contains the `DatasetService` and `FeaturePipeline`?
4. Why is direct coupling between Layer 1 and Layer 5 prohibited?
5. How does ATHENA maintain strict layer dependency boundaries?
6. Which layer hosts the FastAPI REST routers and WebSocket manager?
7. What is the role of `src/athena/core/types.py`?
8. Where are strategy signal generators implemented?
9. Which layer contains the 7-State FSM for autonomous research?
10. What design pattern is used to register extensible strategy plugins?

---

## 8. Practical Exercises

### Exercise 2.1: Audit Layer Boundaries
Run `python -m mypy --strict src` to verify that layer boundaries contain no circular imports or type errors.

### Exercise 2.2: Implement a Monadic Result Check
Write a script using `Result.ok()` and `Result.err()` to handle dataset loading failures gracefully without try/except blocks.
