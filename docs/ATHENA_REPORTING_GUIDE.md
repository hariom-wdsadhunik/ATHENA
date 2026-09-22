# ATHENA Deep-Dive: Reporting & Visualization Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Quantitative Researcher)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. Reporting Engine Architecture

ATHENA implements a multi-format research reporting engine (`athena.reporting`):

```mermaid
flowchart TD
    SimResult["SimulationResult (Equity, Trades, Returns)"] --> Engine["ResearchReportEngine"]
    ValResult["ValidationResult (DSR, PSR, CPCV Splits)"] --> Engine
    Config["ExperimentConfig"] --> Engine
    
    Engine --> Visualizer["SVGVisualizer (Vector Charts)"]
    Visualizer --> Charts["Embedded SVGs (Equity, Drawdown, Monthly Heatmap)"]
    
    Engine --> MD["MarkdownReportRenderer -> report.md"]
    Engine --> JSON["JSONReportRenderer -> report.json"]
    Engine --> HTML["HTMLReportRenderer -> tearsheet.html"]
    
    subgraph Storage_Artifacts ["Artifact Bundle Storage"]
        MD --> Bundle[("artifacts/experiments/<id>/")]
        JSON --> Bundle
        HTML --> Bundle
    end
```

---

## 2. Report Formats & Intended Use

1. **`tearsheet.html`**:
   - **Audience**: Human researcher (Hari Om).
   - **Features**: Standalone zero-dependency HTML file containing embedded CSS, interactive tooltips, responsive SVG equity curves, underwater drawdown plots, and monthly returns heatmaps.
   - **How to View**: Double-click or open directly in Chrome, Edge, or Firefox.
2. **`report.json`**:
   - **Audience**: Machine consumers, AI Scientist, and Knowledge Graph.
   - **Features**: Complete mathematical dump including raw timestamped equity series, individual trade executions, returns moments (mean, variance, skewness, kurtosis), and validation scores.
3. **`report.md`**:
   - **Audience**: Version control archives and pull request audits.
   - **Features**: Clean tabular summary suitable for Git diffing.

---

## 3. Comprehensive Metric Interpretation

### 1. Nominal Sharpe Ratio
- **Definition**: $\widehat{SR} = \frac{\mathbb{E}[R - R_f]}{\sigma(R)} \times \sqrt{252}$ (annualized).
- **Critical Flaw**: Assumes returns are normally distributed and independent. Does not penalize for the number of strategies tried.
- **Rule of Thumb**: A nominal Sharpe of 2.0 found after 500 trial iterations is statistically worthless.

### 2. Probabilistic Sharpe Ratio (PSR)
- **Definition**: Estimates the probability that the true Sharpe ratio is greater than a benchmark $SR^*$, accounting for non-normal skewness ($\gamma_3$) and kurtosis ($\gamma_4$).
- **Rule of Thumb**: Requires $PSR \ge 0.95$ for statistical confidence.

### 3. Deflated Sharpe Ratio (DSR)
- **Definition**: Adjusts the Sharpe ratio downwards based on the **variance of historical trials and sample length**.
- **Crucial Invariant**: **DSR IS NOT SHARPE.** DSR is a probability between $0.0$ and $1.0$.
- **Interpretation**:
  - $DSR < 0.80$: **SEVERE FAILURE.** Edge is almost certainly random noise.
  - $0.80 \le DSR < 0.95$: **INCONCLUSIVE.** Weak evidence; high probability of selection bias.
  - $DSR \ge 0.95$: **STATISTICALLY SIGNIFICANT.** Robust against data snooping.

### 4. Maximum Drawdown & Drawdown Duration
- **Max Drawdown (MDD)**: Largest percentage drop from peak equity to trough.
- **Drawdown Duration**: Number of days/bars spent underwater before recovering to a new equity high.
- **Operator Assessment**: Any strategy with an underwater period exceeding 12 months in backtest will likely be abandoned during live trading.

### 5. Win Rate vs. Profit Factor vs. Payoff Ratio
- **Win Rate**: Percentage of profitable trades.
- **Payoff Ratio**: Average win divided by average loss.
- **Profit Factor**: Gross profits divided by gross losses.
- **Red Flag**: A win rate $> 85\%$ combined with a tiny payoff ratio ($< 0.20$) indicates hidden tail risk (martingale, unhedged short options, or disaster exposure).

---

## 4. Diagnostic Charting Suite (ENG-12)

The `SVGVisualizer` renders charts directly to vector SVG format without requiring heavy Matplotlib or Node dependencies:
- **Cumulative Equity Curve**: Tracks strategy equity against benchmark buy-and-hold.
- **Underwater Drawdown Chart**: Displays percentage declines from historical all-time highs.
- **Monthly Returns Heatmap**: Shows grid of monthly percentages color-coded from dark red (negative) to dark green (positive).
- **Session Range Distribution**: Visualizes intraday volatility across Asian, London, and New York windows.
