# Chapter 8: Vectorized Simulation Engine & Drag Models

## 1. Purpose

### Problem Solved
Event-driven backtesters are often painfully slow (taking minutes to simulate a single experiment) and introduce hidden state bugs. Conversely, naive vectorized simulators ignore market microstructures such as bid-ask spread, linear drag, and commission costs, producing unrealistically optimistic backtest curves.

The **Simulation Engine** (`src/athena/simulation/`) provides a **vectorized backtester** that executes $700,000+$ bar backtests in under $0.5$ seconds while accounting for realistic market drag and transaction cost models.

---

## 2. Architecture & File Structure

```
src/athena/simulation/
├── __init__.py          # Simulator exports
├── engine.py            # SimulationEngine vectorized runner
├── models.py            # BacktestResult, TradeRecord, PerformanceMetrics models
├── slippage.py          # Linear drag slippage model
└── costs.py             # Spread & commission fee calculation models
```

---

## 3. Linear Drag Slippage Model (`src/athena/simulation/slippage.py`)

In real trading, liquidating or acquiring positions impacts market prices proportional to volatility and size. ATHENA models slippage via the **Linear Drag Model**:

$$\text{Slippage} = \text{Drag} \times \sigma_{\text{returns}} \times |\Delta w_t|$$

Where:
- $\text{Drag}$: User-configurable drag coefficient (default $0.1$).
- $\sigma_{\text{returns}}$: Local return volatility.
- $|\Delta w_t|$: Absolute change in target position weight ($|w_t - w_{t-1}|$).

---

## 4. Vectorized Simulation Engine (`src/athena/simulation/engine.py`)

```python
class SimulationEngine:
    """High-throughput vectorized backtest execution engine."""

    def run(
        self,
        table: pa.Table,
        signals: SignalSeries,
        initial_capital: float = 100000.0,
        drag_coefficient: float = 0.1,
        spread_pips: float = 1.0,
        commission_per_lot: float = 7.0,
    ) -> BacktestResult:
        # 1. Compute raw bar returns
        # 2. Multiply by target allocation weights
        # 3. Calculate position transition delta |w_t - w_{t-1}|
        # 4. Deduct linear drag slippage and spread/commission costs
        # 5. Compute cumulative equity curve
        # 6. Extract trades, drawdowns, Sharpe, Sortino, Calmar, and Profit Factor
        # 7. Return BacktestResult
```

---

## 5. Key Metrics Computed (`src/athena/simulation/models.py`)

- **Sharpe Ratio**: Annualised return divided by annualised volatility.
- **Sortino Ratio**: Annualised return divided by downside risk.
- **Calmar Ratio**: Annualised return divided by maximum drawdown.
- **Profit Factor**: Gross profits divided by gross losses.
- **Max Drawdown**: Peak-to-trough decline percentage.
- **Expectancy**: Expected gain per trade unit.

---

## 6. Sequence Diagram: Simulation Flow

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant Sim as SimulationEngine
    participant Slip as LinearDragSlippage
    participant Costs as TransactionCostModel

    Orch->>Sim: run(table, signals, capital=100k)
    Sim->>Sim: Compute Raw Bar Returns (np.diff(close))
    Sim->>Slip: calculate_slippage(returns, position_delta)
    Slip-->>Sim: Slippage Penalty Array
    Sim->>Costs: calculate_costs(trades, spread, commission)
    Costs-->>Sim: Total Fee Deduction
    Sim->>Sim: Compute Net Equity & Drawdowns
    Sim-->>Orch: BacktestResult (Metrics + Equity Curve + Trades)
```

---

## 7. Knowledge Check (10 Questions)

1. How does the Linear Drag Model compute slippage during position changes?
2. What input parameter specifies initial account equity in `SimulationEngine`?
3. How is the Profit Factor defined?
4. What is the execution speed threshold of ATHENA's vectorized simulator?
5. Why are event-driven bar-by-bar loops avoided in ATHENA's simulation engine?
6. What model computes transaction costs like spread and broker commissions?
7. What performance metric measures return relative to downside deviation?
8. What exception is raised if initial capital is zero or negative?
9. How is maximum drawdown calculated from the equity curve?
10. What fields are contained in a `TradeRecord` object?

---

## 8. Practical Exercises

### Exercise 8.1: Run Simulator Benchmark
Run `python -m pytest tests/unit/test_simulation.py` to verify simulator performance and drag model assertions.
