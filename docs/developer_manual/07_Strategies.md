# Chapter 7: Strategy SDK & Signal Models

## 1. Purpose

### Problem Solved
Trading strategy implementations in legacy frameworks often blend signal generation, portfolio sizing, order execution, and error handling into monolithic classes. This makes strategies untestable and difficult to reuse.

The **Strategy SDK** (`src/athena/strategy/`) decouples signal logic into pure functions that ingest feature tables and output normalized target portfolio weights $[-1.0, +1.0]$.

---

## 2. Architecture & File Structure

```
src/athena/strategy/
├── __init__.py          # Strategy SDK exports
├── base.py              # BaseStrategy abstract base class
├── signal.py            # SignalSeries data model & weight validation
└── sdk.py               # Strategy SDK facade, MeanReversion & TrendFollowing strategies
```

---

## 3. Signal Data Model (`src/athena/strategy/signal.py`)

```python
from pydantic import BaseModel, ConfigDict, Field

class SignalSeries(BaseModel):
    """Immutable series of target portfolio allocation weights over time."""
    
    model_config = ConfigDict(frozen=True)

    strategy_id: str = Field(description="Unique strategy identifier")
    timestamps: list[str] = Field(description="ISO-8601 UTC timestamps")
    weights: list[float] = Field(description="Target allocation weights bounded [-1.0, +1.0]")
    
    def validate_weights(self) -> bool:
        """Verifies that all weight values strictly lie within [-1.0, +1.0]."""
        return all(-1.0 <= w <= 1.0 for w in self.weights)
```

---

## 4. Base Strategy Abstract Class (`src/athena/strategy/base.py`)

```python
from abc import ABC, abstractmethod
import pyarrow as pa
from athena.strategy.signal import SignalSeries

class BaseStrategy(ABC):
    """Abstract base class for all quantitative strategies."""

    def __init__(self, strategy_id: str, params: dict[str, Any]) -> None:
        self.strategy_id = strategy_id
        self.params = params

    @abstractmethod
    def generate_signals(self, table: pa.Table) -> SignalSeries:
        """Evaluates strategy rules on feature table and returns target weight signals."""
```

---

## 5. Built-In Strategy Implementations (`src/athena/strategy/sdk.py`)

### 1. `MeanReversionStrategy`
Generates long signals ($+1.0$) when RSI drops below oversold threshold (e.g., $30.0$) and price touches the lower Bollinger Band, and short signals ($-1.0$) when RSI exceeds overbought threshold ($70.0$).

### 2. `TrendFollowingStrategy`
Generates long signals ($+1.0$) when fast EMA crosses above slow EMA and ATR expansion confirms momentum, and short signals ($-1.0$) on bearish EMA crossover.

---

## 6. Sequence Diagram: Signal Generation Flow

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant SDK as StrategySDK
    participant Strat as MeanReversionStrategy
    participant Signal as SignalSeries

    Orch->>SDK: create_strategy("mean_reversion", params)
    SDK-->>Orch: Strategy Instance
    Orch->>Strat: generate_signals(augmented_table)
    Strat->>Strat: Evaluate RSI & Price Rules
    Strat->>Signal: Construct SignalSeries(weights)
    Signal->>Signal: validate_weights()
    Signal-->>Orch: Immutable SignalSeries object
```

---

## 7. Knowledge Check (10 Questions)

1. What target weight range is strictly enforced by `SignalSeries`?
2. What abstract method must be implemented by custom strategies?
3. Which built-in strategy implements RSI and Bollinger Band mean-reversion rules?
4. How are out-of-bounds strategy weights handled?
5. Why are strategy signals expressed as portfolio weights instead of discrete buy/sell orders?
6. Which module contains the strategy plugin registry?
7. What Pydantic model holds the immutable signal output?
8. How does `TrendFollowingStrategy` confirm momentum before issuing signals?
9. Can a strategy access future bar rows during signal evaluation?
10. What exception is raised if a required feature column is missing from the input table?

---

## 8. Practical Exercises

### Exercise 7.1: Unit Test Strategy Signal Output
Run `python -m pytest tests/unit/test_strategy.py` to verify that `MeanReversionStrategy` and `TrendFollowingStrategy` generate valid signals within $[-1.0, +1.0]$.
