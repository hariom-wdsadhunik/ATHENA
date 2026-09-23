# ATHENA Research Strategy Specification: S001

## 1. Research Identity

* **Strategy ID:** S001
* **Strategy Name:** H4 Liquidity Sweep + M5 Engulfing
* **Classification:** Multi-Timeframe Structural Price Action
* **Status:** Implemented & Statically Validated (Awaiting Authorized B0 Execution)
* **Authoritative Implementation:** `src/athena/strategy/s001/`

### Research Question
> "Does a multi-timeframe H4 liquidity-sweep followed by M5 engulfing confirmation produce statistically meaningful risk-adjusted returns at a fixed 1:2 reward-to-risk ratio across ATHENA's FX/Gold historical corpus after accounting for execution drag, confirmation lag, and multiple-testing penalization?"

### Statistical Hypotheses
* **$H_0$ (Null Hypothesis):** The strategy does not provide statistically significant evidence against the null of zero or expected-maximum performance under multiple testing ($DSR < 0.95$).
* **$H_1$ (Alternative Hypothesis):** The strategy produces statistically significant positive risk-adjusted performance after accounting for execution drag, confirmation lag, and multiple-testing penalization ($DSR \ge 0.95$).

---

## 2. Parameter Provenance: Source Claims vs. Source Rules vs. ATHENA Baseline

### A. Source-Reported Reference Metadata (Informational Only)
* **Reported Win Rate:** Approximately $48.6\%$ ($0.486$)
* **Reported Sample Size:** $111$ backtested trades
* **Reported Payoff Ratio:** $1:2$ ($2.0\text{R}$)
* *Note on Transaction Drag:* The original YouTube source did **not** establish realistic execution friction, slippage models, spread drag, or commission costs. ATHENA applies institutional transaction drag independently.

### B. Source-Specified Structural Rules
* **Context Timeframe:** H4 (4-Hour) structural market context.
* **Execution Timeframe:** M5 (5-Minute) intraday execution and confirmation.
* **Strict 5-Bar Williams Fractal:**
  * High Fractal at bar $t$:
    $$High[t] > High[t-2] \quad \land \quad High[t] > High[t-1] \quad \land \quad High[t] > High[t+1] \quad \land \quad High[t] > High[t+2]$$
  * Low Fractal at bar $t$:
    $$Low[t] < Low[t-2] \quad \land \quad Low[t] < Low[t-1] \quad \land \quad Low[t] < Low[t+1] \quad \land \quad Low[t] < Low[t+2]$$
  * ALL FOUR comparisons are strictly inequality-based ($>$ or $<$). If any neighboring high or low is equal (e.g. $High[t] == High[t-2]$ or $High[t] == High[t+2]$), the fractal is strictly rejected.
* **Liquidity Sweep:** M5 price breaches established H4 fractal extreme and returns inside.
* **Engulfing Confirmation:** Strict body engulfing candle pattern in the reversal direction.
* **Next-Bar Execution:** Entry executed on the open of the next M5 bar.
* **Stop Loss:** Placed beyond the sweep extreme.
* **Take Profit:** Fixed $1:2$ reward-to-risk ratio ($TP = 2\text{R}$).

### C. ATHENA Quantitative Baseline Parameters (Falsifiable Hypotheses)
| Parameter | Value | Provenance | Rationale / Mathematical Rule |
| :--- | :--- | :--- | :--- |
| **Fractal Confirmation Lag** | $t+2$ Close | ATHENA Baseline | Zero look-ahead leakage firewall ($T \ge CloseTimestamp(t+2)$) |
| **Fractal Expiry** | 60 H4 Bars | ATHENA Baseline | Finite level relevance horizon ($240\text{ hours}$) |
| **Level Deduplication** | $0.5 \times \text{H4 ATR}_{14}$ | ATHENA Baseline | Replacement of older level if within threshold |
| **Sweep Return Window** | 3 M5 Bars | ATHENA Baseline | Rapid liquidity rejection requirement |
| **Max Sweep Penetration**| $1.0 \times \text{H4 ATR}_{14}$ | ATHENA Baseline | Beyond $1.0 \times ATR$ is classified as breakout, not sweep |
| **Confirmation Window** | 12 M5 Bars | ATHENA Baseline | Reversal confirmation timeout from sweep start |
| **Engulfing Multiplier** | $1.1\times$ Previous Body | ATHENA Baseline | Strict body engulfing with momentum threshold |
| **Boundary Rejection** | Strict Inequality | ATHENA Baseline | Reject confirmation if $Close[k] == Open[k-1]$ |
| **Entry Timing** | Open of M5 Bar $k+1$ | ATHENA Baseline | Causal entry after bar close; no intrabar fill |
| **Stop Loss Buffer** | Sweep Extreme $\pm 0.1 ATR$ | ATHENA Baseline | Placed beyond sweep range with buffer |
| **Minimum Stop Distance**| $> 1.5 \times \text{M5 ATR}_{14}$ | ATHENA Baseline | Strict inequality rejection if $\le 1.5 \times ATR$ |
| **Collision Precedence** | Stop Loss Wins | ATHENA Baseline | Pessimistic execution assumption |
| **Maximum Hold Duration**| 144 M5 Bars | ATHENA Baseline | Exit at open of bar 145 if neither SL/TP touched |
| **Position Concurrency** | 1 Position / Symbol | ATHENA Baseline | Strict capital allocation ceiling |

---

## 3. Transaction Drag & Unit Mapping Conventions

In ATHENA's `LinearSlippageModel`:
$$\text{Fee} = \text{Notional} \times \text{FeeRate}$$
$$\text{Slippage} = \text{Price} \times \text{SlippageCoeff}$$

### Asset-Specific Baseline Assumptions:
1. **XAUUSD (Gold):**
   * Spread Drag: 0.25 price units ($\sim 0.0001875$ relative at 1333.00)
   * Slippage Gamma: $0.00005$
   * Commission Rate: $0.00003$
   * Tick Size: $0.01$ native price units
2. **EURUSD:**
   * Spread: $0.00008$
   * Slippage Gamma: $0.00002$
   * Commission Rate: $0.00003$
   * Tick: $0.00001$, Pip: $0.00010$
3. **GBPUSD:**
   * Spread: $0.00012$
   * Slippage Gamma: $0.00003$
   * Commission Rate: $0.00003$
   * Tick: $0.00001$, Pip: $0.00010$
4. **USDJPY:**
   * Spread: $0.010$
   * Slippage Gamma: $0.00002$
   * Commission Rate: $0.00003$
   * Tick: $0.001$, Pip: $0.010$

---

## 4. Planned Research Execution Phases

* **Phase B0 — Baseline Empirical Evaluation:**
  * Asset: `XAUUSD`
  * Execution Data: `DS_000002` (5m)
  * Context Data: `DS_000005` (4h)
  * Period: `2016-08-08` through `2022-12-31`
  * Mode: Unoptimized baseline run ($N=1$ trial)
  * Primary Gates: Trade Count $\ge 100$, Expectancy $> 0$, $DSR \ge 0.95$.
* **Phase B1 — Cross-Asset Validation:**
  * Unchanged baseline evaluated across `EURUSD`, `GBPUSD`, and `USDJPY`.

---

## 5. Verification Status

* **Unit Test Suite:** `tests/unit/test_s001_components.py` (Passing)
* **Zero-Leakage Invariance Suite:** `tests/unit/test_s001_leakage.py` (Passing, 15 invariants verified)
* **B0 Readiness Status:** **B0 READY**
