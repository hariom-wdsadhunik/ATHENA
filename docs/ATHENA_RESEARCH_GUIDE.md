# ATHENA Deep-Dive: Research Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Quantitative Researcher & Strategist)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. Scientific Quantitative Research Philosophy

In quantitative finance, backtest profitability is easy to fabricate and almost always illusory. If you test 100 variations of an indicator with random parameters, approximately 5 will appear statistically significant at the 95% confidence level purely by chance.

ATHENA is designed around **Popperian Falsification**:
- We do not seek to "prove" a strategy works.
- We attempt with maximum mathematical aggression to **disprove** and **break** the hypothesis.
- Only strategies that survive severe out-of-sample penalties, multiple testing deflations, and realistic execution friction are considered candidate anomalies.

---

## 2. The Research Execution Lifecycle

Every research inquiry follows this rigorous 7-stage deterministic flow:

```mermaid
flowchart TD
    S1["1. Hypothesis & Config"] -->|Pydantic Schema Validation| S2["2. Data Loading & Cleaning"]
    S2 -->|Strict Monotonic OHLCV Table| S3["3. Causal Feature Engineering"]
    S3 -->|Zero-Leakage FeatureMatrix| S4["4. Strategy Signal Generation"]
    S4 -->|Discrete Target Positions (-1, 0, 1)| S5["5. Execution Simulation"]
    S5 -->|Linear Slippage & Fee Drag Applied| S6["6. Statistical Falsification"]
    S6 -->|DSR, PSR, CPCV & Bootstrap Gates| S7["7. Artifact Hashing & Reporting"]
    
    subgraph Gate_Check ["Statistical Acceptance Gate"]
        S6 --> Gate{"DSR >= 0.95 & CPCV Valid?"}
        Gate -->|Yes| Supported["Hypothesis Supported (Candidate Anomaly)"]
        Gate -->|No| Refuted["Hypothesis Refuted (Reject / Document in KG)"]
    end
```

---

## 3. Formulating a Falsifiable Hypothesis

A valid quantitative hypothesis must specify:
1. **Economic or Behavioral Mechanism**: Why does this price distortion exist? (e.g., "Institutional order execution at London open creates localized directional momentum before liquidity stabilizes").
2. **Measurable Structural Prediction**: How can the phenomenon be detected without reference to future price? (e.g., "When 15M ATR expands to 1.5x the 20-period moving average within the first 60 minutes of London session").
3. **Execution Invariant**: What entry, exit, and risk boundary governs the trade?
4. **Falsification Threshold**: At what statistical threshold is the idea deemed dead? (e.g., "If Deflated Sharpe Ratio drops below 0.95 or if profitability vanishes when slippage is increased to 0.75 pips").

---

## 4. Multiple Testing Control & Deflated Sharpe Ratio (DSR)

### The Danger of Selection Bias
When an analyst searches through 500 combinations of indicators, the highest observed Sharpe ratio is a severely biased estimator of future performance.

### The Mathematics of DSR
The Deflated Sharpe Ratio ($DSR$), formulated by Marcos López de Prado and David Bailey, calculates the probability that the estimated Sharpe ratio ($\widehat{SR}$) is statistically greater than zero, given:
- The variance of trials tested ($V[\{\widehat{SR}_n\}]$)
- The total number of independent/correlated trials ($N$)
- The skewness ($\gamma_3$) and kurtosis ($\gamma_4$) of returns
- The sample length ($T$)

$$DSR = PSR\left(\widehat{SR}_0\right) = Z\left[ \frac{\left(\widehat{SR} - \widehat{SR}_0\right)\sqrt{T-1}}{\sqrt{1 - \gamma_3 \widehat{SR} + \frac{\gamma_4 - 1}{4}\widehat{SR}^2}} \right]$$

Where the expected maximum Sharpe ratio under the null hypothesis of zero skill ($\widehat{SR}_0$) increases with the number of trials tested:

$$\widehat{SR}_0 \approx \sqrt{2 \ln N} + \frac{\gamma}{\sqrt{2 \ln N}}$$

### Interpretation Rule
- **DSR < 0.95**: **REJECT.** The result is statistically indistinguishable from random data mining.
- **DSR $\ge$ 0.95**: **PASS.** High statistical confidence that the edge is non-zero after accounting for selection bias.

---

## 5. Combinatorial Purged Cross-Validation (CPCV)

Standard $k$-fold cross validation assumes independent and identically distributed ($i.i.d.$) samples. Financial time series violate this assumption due to serial correlation, trend persistence, and overlapping signal holding periods.

ATHENA implements **Combinatorial Purged Cross-Validation (CPCV)** (`athena.validation.cross_val`):
1. **Partitioning**: Divides $T$ historical observations into $N$ equal continuous time blocks.
2. **Combinations**: Generates all $\binom{N}{k}$ combinations of test sets.
3. **Purging**: Removes training observations immediately preceding test periods to eliminate information bleed.
4. **Embargoing**: Removes training observations immediately following test periods to prevent auto-regressive post-test contamination.
5. **Path Reconstruction**: Reassembles out-of-sample paths to generate a distribution of out-of-sample Sharpe ratios.

---

## 6. Frozen Research Foundations: R001 & R002

ATHENA's empirical baseline rests upon two frozen, immutable empirical research programs:

### R001: Market Session Structure Program
- **Location**: `src/athena/research/r001/`
- **Objective**: Evaluated directional persistence, Path-Based Expansion Ratio (PBER), and volatility across UTC trading day blocks (Asian, London, New York, Close).
- **Core Methodology**: Non-parametric tests (Friedman, Wilcoxon signed-rank), Holm-Bonferroni Family A & B adjustments, and block bootstrap resampling.
- **Key Empirical Finding**: London open produces the highest rate of directional expansion (PBER), while Asian session exhibits strong mean-reversion characteristics.
- **Governance**: FROZEN RESEARCH. Must not be altered or re-run with modified parameters.

### R002: Intraday Session Volatility Hierarchy Program
- **Location**: `src/athena/research/r002/`
- **Objective**: Falsification study testing whether the volatility hierarchy ($London > New York > Asian$) is invariant across symbols, timeframes, temporal splits, and regimes.
- **Key Methodologies**: Normalized Session Range (NSR), Stationary Block Bootstrap, Four Robustness Gates.
- **Crucial Methodological Insight**: Established the **multi-resolution pseudo-replication qualification**. Demonstrates that running statistical tests on 5M, 15M, 1H, and 4H bars from the exact same symbol does not yield independent confirmation; it merely resamples the same underlying price trajectory.
- **Governance**: FROZEN RESEARCH.

---

## 7. Ten Rules for Rigorous Strategy Research

1. **Never optimize parameters before testing the baseline**: If a strategy does not show raw edge with default parameters, optimization is merely curve-fitting to historical noise.
2. **Always include realistic slippage**: In Forex and Metals, spread and execution delay are major profit drains. Never backtest with 0 slippage.
3. **Always check sample size**: Fewer than 100 trades over 2 years provides insufficient statistical power.
4. **Beware of regime shifts**: A strategy that performs well in high-volatility 2020 may fail completely in low-volatility 2024. Use ATHENA's regime decomposition.
5. **Separate private data**: Never commit proprietary market data files to Git.
6. **Ensure feature causality**: All rolling windows must use `.shift(1)` or equivalent causal indexing.
7. **Document failed hypotheses**: Knowing what does *not* work is as valuable as discovering what does. Record refuted strategies in the Knowledge Graph.
8. **Do not use synthetic data for production validation**: Synthetic price paths cannot replicate genuine liquidity gaps and behavioral shocks.
9. **Require DSR $\ge$ 0.95**: Do not compromise on multiple testing correction.
10. **Treat backtest profit as a hypothesis, not a result**: Real trading is harder than simulation in every measurable way.
