# S001 Failure-Mechanism Analysis

**Strategy:** S001 — H4 Liquidity Sweep + M5 Engulfing  
**Analysis Identifier:** `EXP_S001_FAILURE_MECHANISM_ANALYSIS`  
**Execution Timestamp:** 2026-09-23T09:34:00Z  
**Current Git Commit:** `8237108d9f9c71c9de067c7543b56fca3f71f4b1`  
**B0 Execution Commit:** `9df679d`  
**B1 Execution Commit:** `87640f3`  
**B1 Doc Correction Commit:** `8237108`  
**Governance Mode:** Strict / Research-Grade Forensic Analysis  
**Status:** **COMPLETED — DESCRIPTIVE FORENSIC CLOSURE**

---

> [!NOTE]
> **Scientific Notice:** This analysis does not constitute a new backtest, parameter search, or strategy optimization. It is a strictly descriptive forensic evaluation of already-executed, immutable empirical artifacts from baseline experiments B0 and B1 to determine what observable properties of trade outcomes co-occur with negative realized expectancy.

---

## 1. Objective

The objective of this analysis is to answer the pre-registered research forensic question:

> *"What observable characteristics of the frozen S001 trade outcomes explain the negative realized expectancy and risk-adjusted performance observed in B0 and B1?"*

This investigation evaluates the empirical mechanisms underlying the negative performance without introducing parameter tuning, threshold modification, asset selection, or post-hoc data filtering.

---

## 2. Frozen Experimental Inputs

All analyses evaluate the frozen, unoptimized S001 research specification:

| Parameter | Specification | Simulation Value |
| :--- | :--- | :--- |
| **Context Timeframe** | H4 (Williams Fractal detection) | 4-Hour bars |
| **Execution Timeframe** | M5 (Sweep & Engulfing confirmation) | 5-Minute bars |
| **Fractal Definition** | Strict 5-bar Williams Fractal | Strict interior peak, strict outer bounds |
| **Fractal Confirmation** | Bar $t+2$ close | Strictly causal 2-bar lag |
| **Level Lifecycle** | State machine | CANDIDATE $\to$ ACTIVE $\to$ SWEPT $\to$ MITIGATED |
| **Level Expiry** | 60 H4 bars without sweep | Invalidation window |
| **Level Deduplication** | $0.5 \times \text{ATR14}_{\text{H4}}$ | Older level discarded |
| **Sweep Invalidation** | $> 1.0 \times \text{ATR14}_{\text{H4}}$ | Penetration treated as breakout |
| **Return-Inside Window** | 3 M5 bars | Must close back inside swept level |
| **Confirmation Window** | 12 M5 bars from return-inside | Engulfing candle completion |
| **Engulfing Multiplier** | $1.1 \times$ previous body | Strict boundary equality rejected |
| **Stop Loss Placement** | Sweep extreme $\pm 0.1 \times \text{ATR14}_{\text{M5}}$ | Structural stop buffer |
| **Minimum Stop Gate** | Strict $> 1.5 \times \text{ATR14}_{\text{M5}}$ | Volatility floor |
| **Take-Profit Target** | Nominal $1:2$ RR ($2.0 \times \text{Stop Distance}$) | Fixed multiplier |
| **Entry Timing** | Bar $k+1$ Open | Exact open following confirmation |
| **Intrabar Precedence** | Stop Loss before Take Profit | Pessimistic collision resolution |
| **Maximum Hold** | 144 M5 bars (12.0 hours) | Exit at Open of bar 145 |
| **Position Concurrency**| Maximum 1 position per symbol | No overlapping exposures |
| **Position Sizing** | Unit sizing ($Q = 1.0$) | Fixed contract/lot size |

---

## 3. Data Sources

The analysis relies exclusively on existing immutable empirical artifacts stored in the repository:

1. **B0 Baseline Artifacts** (`artifacts/s001_b0/`):
   - `trade_ledger.parquet` (524 trades, XAUUSD 2016-08-08 to 2022-12-31, SHA-256: `9478fcf7095b871c8282be3fa3c58852e72084b6cefb548c2e99d3632cf4cb47`)
   - `summary_metrics.json`, `yearly_breakdown.json`, `daily_equity_curve.csv`, `leakage_audit.json`
2. **B1 Cross-Asset Artifacts** (`artifacts/s001_b1/`):
   - `xauusd/trade_ledger.parquet` (172 trades, SHA-256: `785d115e5ec02cb5578703a6bc4d7f7fa203b5736735e5d34190ba337f7a750c`)
   - `eurusd/trade_ledger.parquet` (170 trades, SHA-256: `ad338b8aa83f3e1b7fcf7cbb88ce1dc7c5dbd14ec7feefd35fe283e18a4d4ea0`)
   - `gbpusd/trade_ledger.parquet` (164 trades, SHA-256: `1893c5d6c8e31fc5770425cc02cbe38b4d08b3ba9f493cf02b9b776269ebf423`)
   - `usdjpy/trade_ledger.parquet` (129 trades, SHA-256: `4cf9986b62fc625d2ba8b4566b6c167d34176aeae65979f4a974b6df070fc78c`)
   - Cross-asset aggregated summaries and multiple-testing evaluations under `artifacts/s001_b1/cross_asset/`

Total empirical sample size evaluated: **1,159 closed institutional trades** (B0: 524 trades, B1: 635 trades).

---

## 4. B0 Observed Behavior

In Phase B0, S001 was evaluated on XAUUSD over a 6.4-year period (2016-08-08 to 2022-12-31):
- **Total Trades:** 524
- **Win Rate:** 34.54% (181 winning trades, 343 losing trades)
- **Gross P&L:** -\$49.05 USD
- **Total Transaction Friction:** \$259.88 USD (Spread: \$131.00, Slippage: \$80.55, Commission: \$48.33)
- **Net P&L:** -\$308.93 USD
- **Mean Gross R:** -0.0504 R
- **Mean Net R:** -0.2430 R
- **Annualized Daily Sharpe Ratio:** -0.9057
- **Deflated Sharpe Ratio (DSR):** 0.010765 ($p = 0.9892$, failed $DSR \ge 0.95$ gate)

---

## 5. B1 Observed Behavior

In Phase B1, the frozen strategy was evaluated across ATHENA's 4 canonical assets over a standardized 2.3-year common period (2024-01-02 to 2026-07-15):
- **Total Trades:** 635 (XAUUSD: 172, EURUSD: 170, GBPUSD: 164, USDJPY: 129)
- **Overall Win Rate:** 30.08% (191 winning trades, 444 losing trades)
- **Combined In-Sample (IS) Win Rate:** 30.75%
- **Combined Out-of-Sample (OOS) Win Rate:** 28.33%
- **Mean Gross R:** -0.1600 R
- **Mean Net R:** -0.3428 R
- **Annualized Portfolio Sharpe:** IS: -3.08, OOS: -2.31, Full: -2.02
- **Deflated Sharpe Ratio (DSR):** Full: 0.000007 ($p = 0.999993$, failed $DSR \ge 0.95$ gate)
- **Multiple-Testing Adjusted p-values ($M=4$):** 1.0000 across Bonferroni, Holm, and Benjamini-Hochberg

---

## 6. Exit Composition

Exit reason distributions reflect how positions terminated relative to target, stop, and timeout boundaries:

### Empirical Exit Breakdown

| Experiment | Exit Reason | Trade Count | Percentage | Win Count | Loss Count | Win Rate | Mean Net R | Median Net R | Mean Holding Bars |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **B0 (XAUUSD)** | `STOP_LOSS` | 318 | 60.69% | 0 | 318 | 0.00% | -1.2089 R | -1.1773 R | 24.66 bars (2.1h) |
| | `TAKE_PROFIT` | 125 | 23.85% | 125 | 0 | 100.00% | +1.7861 R | +1.7978 R | 38.54 bars (3.2h) |
| | `MAX_HOLD_EXPIRED` | 81 | 15.46% | 56 | 25 | 69.14% | +0.4179 R | +0.3590 R | 145.00 bars (12.1h) |
| | **B0 Total** | **524** | **100.0%** | **181** | **343** | **34.54%** | **-0.2430 R** | **-1.1007 R** | **46.68 bars (3.9h)** |
| **B1 (Combined)** | `STOP_LOSS` | 411 | 64.72% | 0 | 411 | 0.00% | -1.1896 R | -1.1629 R | 27.14 bars (2.3h) |
| | `COLLISION_SL` | 2 | 0.31% | 0 | 2 | 0.00% | -1.1913 R | -1.1913 R | 22.00 bars (1.8h) |
| | `TAKE_PROFIT` | 144 | 22.68% | 144 | 0 | 100.00% | +1.7807 R | +1.8121 R | 39.53 bars (3.3h) |
| | `MAX_HOLD_EXPIRED` | 78 | 12.28% | 47 | 31 | 60.26% | +0.2209 R | +0.1495 R | 145.00 bars (12.1h) |
| | **B1 Total** | **635** | **100.0%** | **191** | **444** | **30.08%** | **-0.3428 R** | **-1.0901 R** | **46.06 bars (3.8h)** |

### Observed Exit Dynamics
1. **Stop Loss Dominance:** Full stop loss executions (including the 2 collision events) co-occur in 60.69% of B0 trades and 65.04% of B1 trades.
2. **Stop-to-Target Asymmetry:** The observed ratio of stop-outs to full target hits was $2.54 : 1$ in B0 and $2.87 : 1$ in B1.
3. **Collision Rarity:** Dual-touch intrabar collisions (where high and low of a single M5 bar breached both SL and TP) occurred in only 2 of 635 B1 trades (0.31%) and 0 of 524 B0 trades (0.00%), confirming that pessimistic SL precedence is an edge-case guard rather than a primary driver of negative returns.

---

## 7. Realized Payoff Distribution

While the strategy contract specifies a nominal $1:2$ reward-to-risk ratio (TP at $2.0 \times$ stop distance), the empirical distribution demonstrates **payoff compression**:

### Nominal vs Realized Expectancy Parameters

| Metric | Nominal Specification | B0 Observed Sample | B1 Combined Observed |
| :--- | :--- | :--- | :--- |
| **Nominal Reward-to-Risk** | 2.0000 | 2.0000 | 2.0000 |
| **Realized Mean Winner R** | +2.0000 R | +1.4619 R | +1.5051 R |
| **Realized Median Winner R**| +2.0000 R | +1.7396 R | +1.7624 R |
| **Realized Mean Loser R** | -1.0000 R | -1.1426 R | -1.1377 R |
| **Realized Median Loser R** | -1.0000 R | -1.1614 R | -1.1495 R |
| **Realized Payoff Ratio ($\bar{R}_w / \|\bar{R}_l\|$)** | **2.0000** | **1.2795** | **1.3230** |
| **Pure TP / Pure SL Payoff** | 2.0000 | 1.4775 | 1.4970 |
| **Break-Even Win Rate Required** | **33.33%** | **43.87%** | **43.05%** |
| **Observed Realized Win Rate** | ~48.6% (source claim) | **34.54%** | **30.08%** |
| **Win Rate Deficit** | +15.27% (source claim) | **-9.33%** | **-12.97%** |
| **Realized Average R** | +0.035 R (at 34.5% WR) | **-0.2430 R** | **-0.3428 R** |

### Mathematical Expectancy Decomposition
The expected return per trade $E[R]$ follows the identity:
$$E[R] = p \cdot \bar{R}_w - (1-p) \cdot |\bar{R}_l|$$
Where $p$ is the win rate, $\bar{R}_w$ is the mean winning R, and $\bar{R}_l$ is the mean losing R.

Break-even occurs when $E[R] = 0$:
$$p^* = \frac{|\bar{R}_l|}{\bar{R}_w + |\bar{R}_l|} = \frac{1}{1 + \text{Payoff Ratio}}$$

- At the nominal $1:2$ ratio ($\bar{R}_w = 2.0, \bar{R}_l = -1.0$), $p^* = \frac{1}{1 + 2.0} = 33.33\%$. The B0 win rate of 34.54% would have been nominally profitable if nominal payouts were achieved.
- However, transaction costs expand average losses to $-1.14\text{ R}$ and reduce pure TP gains to $+1.78\text{ R}$, while timeout exits dilute the winning average to $+1.46\text{ R}$ – $+1.51\text{ R}$.
- This compresses the realized payoff ratio to $\sim 1.28$ – $1.32$.
- At a payoff ratio of $1.28$, break-even requires $p^* = 43.87\%$. Because the empirical win rate is only $30.08\%$ – $34.54\%$, the strategy operates with a persistent win-rate deficit of $9.3\%$ to $13.0\%$.

### Quantiles of the R-Multiple Distribution

| Quantile | B0 Full ($N=524$) | B0 Winners ($N=181$) | B0 Losers ($N=343$) | B1 Full ($N=635$) | B1 Winners ($N=191$) | B1 Losers ($N=444$) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **p5** | -1.3893 R | +0.2564 R | -1.4321 R | -1.3914 R | +0.1652 R | -1.4294 R |
| **p10** | -1.3169 R | +0.4104 R | -1.3649 R | -1.3103 R | +0.4526 R | -1.3479 R |
| **p25** | -1.2142 R | +1.1491 R | -1.2639 R | -1.2023 R | +1.3530 R | -1.2356 R |
| **p50 (Median)**| **-1.1007 R** | **+1.7396 R** | **-1.1614 R** | **-1.0901 R** | **+1.7624 R** | **-1.1495 R** |
| **p75** | +1.4251 R | +1.8434 R | -1.1036 R | +0.9602 R | +1.8730 R | -1.0797 R |
| **p90** | +1.8177 R | +1.8940 R | -1.0566 R | +1.8323 R | +1.9283 R | -1.0295 R |
| **p95** | +1.8840 R | +1.9094 R | -0.3991 R | +1.9004 R | +1.9474 R | -0.5925 R |

The median loss across both experiments is $-1.15$ to $-1.16\text{ R}$ (strictly worse than $-1.0\text{ R}$), while the median win is $+1.74$ to $+1.76\text{ R}$ (strictly less than $+2.0\text{ R}$).

---

## 8. Maximum-Hold Behavior

The frozen specification enforces a maximum holding period of 144 M5 bars (12.0 hours), closing positions at the Open of bar 145 if neither target nor stop has triggered.

### Observed Timeout Statistics

| Metric | B0 XAUUSD | B1 Combined | B1 XAUUSD | B1 EURUSD | B1 GBPUSD | B1 USDJPY |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Total Max Hold Trades** | 81 | 78 | 23 | 22 | 17 | 16 |
| **Share of Total Trades** | 15.46% | 12.28% | 13.37% | 12.94% | 10.37% | 12.40% |
| **Winning Exits ($R > 0$)** | 56 (69.14%) | 47 (60.26%) | 15 (65.22%) | 13 (59.09%) | 8 (47.06%) | 11 (68.75%) |
| **Losing Exits ($R < 0$)** | 25 (30.86%) | 31 (39.74%) | 8 (34.78%) | 9 (40.91%) | 9 (52.94%) | 5 (31.25%) |
| **Mean Net R** | +0.4179 R | +0.2209 R | +0.3340 R | +0.1342 R | +0.0768 R | +0.3308 R |
| **Median Net R** | +0.3590 R | +0.1495 R | +0.2764 R | +0.1256 R | -0.0681 R | +0.3332 R |
| **Std Dev of R** | 0.6229 R | 0.6789 R | 0.6756 R | 0.6558 R | 0.7671 R | 0.6560 R |
| **Mean Progression to Target**| +23.86% | +13.82% | +19.34% | +9.24% | +6.67% | +20.00% |

### Analytical Role of Maximum-Hold
1. **High Nominal Win Rate in Timeouts:** 60.26% to 69.14% of expired positions were in positive territory at bar 145.
2. **Payoff Truncation:** Despite winning the majority of timeout exits, the average gain was only $+0.22\text{ R}$ to $+0.42\text{ R}$ (compared to $+1.78\text{ R}$ for full TP). This pulls down the overall mean winning trade from $\sim 1.78\text{ R}$ to $\sim 1.46\text{ R} - 1.51\text{ R}$.
3. **Stagnation Signature:** At bar 145, price had progressed on average only 13.8% to 23.9% of the distance toward the take-profit target, indicating that setups that fail to reach TP within ~40 bars tend to stall into dead-reckoning drift.

---

## 9. Transaction-Cost Decomposition

Execution drag is modeled with fixed institutional half-spread, proportional slippage, and proportional commissions:

### Cost Drag by Asset and Corpus

| Asset / Corpus | Trades | Gross P&L | Spread Cost | Slippage Cost | Commission | Total Cost | Net P&L | Friction / Net Loss | Mean Gross R | Mean Net R | Mean R Drag |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **B0 XAUUSD** | 524 | -\$49.05 | \$131.00 | \$80.55 | \$48.33 | \$259.88 | -\$308.93 | **84.12%** | -0.0504 R | -0.2430 R | **0.1926 R** |
| **B1 XAUUSD** | 172 | -\$843.86 | \$43.00 | \$58.00 | \$34.80 | \$135.80 | -\$979.66 | 13.86% | -0.4020 R | -0.5042 R | **0.1022 R** |
| **B1 EURUSD** | 170 | -\$0.0267 | \$0.0136 | \$0.0077 | \$0.0114 | \$0.0327 | -\$0.0594 | 55.05% | -0.0784 R | -0.2935 R | **0.2151 R** |
| **B1 GBPUSD** | 164 | -\$0.0153 | \$0.0197 | \$0.0130 | \$0.0130 | \$0.0457 | -\$0.0610 | 74.92% | -0.0490 R | -0.3012 R | **0.2522 R** |
| **B1 USDJPY** | 129 | -2.6268 J | 1.2900 J | 0.7821 J | 1.1733 J | 3.2455 J | -5.8723 J | 55.27% | -0.0858 R | -0.2452 R | **0.1594 R** |
| **B1 Aggregate**| 635 | — | — | — | — | — | — | — | -0.1600 R | -0.3428 R | **0.1828 R** |

### Relative Drag Contributions
1. **Friction per Trade:** Across both experiments, transaction costs extracted between $0.1022\text{ R}$ and $0.2522\text{ R}$ per trade (averaging $\sim 0.183\text{ R}$ across B1 and $\sim 0.193\text{ R}$ in B0).
2. **Gross vs Net Comparison:**
   - In B0, gross P&L was near break-even (-\$49.05 over 6.4 years), but friction added \$259.88 in negative drag, responsible for 84.12% of the net dollar loss.
   - In B1 FX pairs (EURUSD, GBPUSD, USDJPY), gross R was slightly negative ($-0.049\text{ R}$ to $-0.086\text{ R}$), but transaction friction amplified net losses by $3\times$ to $6\times$ ($-0.245\text{ R}$ to $-0.301\text{ R}$).
3. **Win Rate Erosion:** Friction caused 0 trades to flip from win to loss in B0, and 3 trades (0.47%) in B1, indicating that friction acts primarily by widening loss magnitudes and truncating win magnitudes rather than converting marginal winners into losers.

---

## 10. Holding Duration

### Duration by Exit Reason

| Corpus | Exit Class | Count | Mean Bars | Median Bars | Min Bars | Max Bars | Mean Duration (Hours) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **B0 XAUUSD** | `STOP_LOSS` | 318 | 24.66 | 14.5 | 2 | 144 | 2.1 hours |
| | `TAKE_PROFIT` | 125 | 38.54 | 31.0 | 2 | 140 | 3.2 hours |
| | `MAX_HOLD_EXPIRED` | 81 | 145.00 | 145.0 | 145 | 145 | 12.1 hours |
| | **All Trades** | **524** | **46.68** | **23.0** | **2** | **145** | **3.9 hours** |
| **B1 Combined** | `STOP_LOSS` | 411 | 27.14 | 14.0 | 2 | 141 | 2.3 hours |
| | `COLLISION_SL` | 2 | 22.00 | 22.0 | 3 | 41 | 1.8 hours |
| | `TAKE_PROFIT` | 144 | 39.53 | 28.0 | 2 | 144 | 3.3 hours |
| | `MAX_HOLD_EXPIRED` | 78 | 145.00 | 145.0 | 145 | 145 | 12.1 hours |
| | **All Trades** | **635** | **46.06** | **21.0** | **2** | **145** | **3.8 hours** |

### Duration Correlation with Realized R
- **B0 XAUUSD:**
  - Pearson correlation $r(\text{bars}, R) = +0.3024$ ($p < 10^{-11}$)
  - Spearman rank correlation $\rho(\text{bars}, R) = +0.4049$ ($p < 10^{-20}$)
- **B1 Combined:**
  - Pearson correlation $r(\text{bars}, R) = +0.2500$ ($p < 10^{-10}$)
  - Spearman rank correlation $\rho(\text{bars}, R) = +0.4181$ ($p < 10^{-28}$)

### Interpretation of Correlation
The positive correlation between holding bars and R is driven by exit class asymmetry:
- Stop-outs occur quickly (median 14 bars / 70 minutes), terminating losers in the negative tail.
- Full target hits require more time to traverse the $2.0 \times$ stop distance (median 28–31 bars / ~2.5 hours).
- Max-hold exits persist to bar 145, where 60%–69% of trades carry small positive R.
- This creates an observed positive relationship between holding time and return outcome.

---

## 11. Trade Frequency

### Frequency and Temporal Dispersion

| Metric | B0 XAUUSD | B1 Combined (4 Assets) | B1 XAUUSD | B1 EURUSD | B1 GBPUSD | B1 USDJPY |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Observation Span (Days)** | 2,335.5 days (6.4y) | 924.5 days (2.5y) | 924.5 days | 859.3 days | 814.9 days | 859.3 days |
| **Total Trades** | 524 | 635 | 172 | 170 | 164 | 129 |
| **Average Trades / Month** | 6.82 trades | 20.48 trades | 5.55 trades | 5.86 trades | 5.86 trades | 4.45 trades |
| **Median Trades / Month** | 7.00 trades | 21.00 trades | 5.00 trades | 6.00 trades | 6.00 trades | 4.00 trades |
| **Min / Max Trades / Month** | 3 / 13 | 4 / 32 | 1 / 11 | 1 / 13 | 1 / 13 | 1 / 10 |
| **Mean Inter-Trade Gap** | 106.0 hours (4.4d) | 34.9 hours (1.5d) | 129.3 hours (5.4d)| 121.3 hours (5.1d)| 119.5 hours (5.0d)| 160.0 hours (6.7d)|
| **Median Inter-Trade Gap** | 82.8 hours (3.5d) | 20.2 hours (0.8d) | 98.4 hours (4.1d) | 88.0 hours (3.7d) | 73.1 hours (3.0d) | 114.7 hours (4.8d)|
| **Max Inter-Trade Gap** | 566.3 hours (23.6d)| 489.6 hours (20.4d)| 555.2 hours (23.1d)| 532.7 hours (22.2d)| 581.3 hours (24.2d)| 888.7 hours (37.0d)|

### Trade Sparsity Observation
- At the single-asset level, S001 generates an average of only 4.5 to 6.8 trades per month.
- The median gap between entries is 3.0 to 4.8 days per instrument, with occasional quiet periods extending beyond 20–30 days.
- Across four pooled assets in B1, frequency increases to $\sim 20.5$ trades per month, yet each individual asset remains a sparse event generator.

### Intraday Entry Timing
Trade entries cluster during high-liquidity market overlap windows:
- Top entry hours (UTC): **15:00 UTC** (NY Open / London overlap), **16:00 UTC**, **17:00 UTC**, and **09:00–10:00 UTC** (London Open).
- Very low entry activity during Asian session late hours (21:00–04:00 UTC).

---

## 12. Asset-Level Descriptive Comparison

Comparing individual asset performance reveals broad consistency across markets:

| Metric | B0 XAUUSD | B1 XAUUSD | B1 EURUSD | B1 GBPUSD | B1 USDJPY |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Historical Period** | 2016–2022 | 2024–2026 | 2024–2026 | 2024–2026 | 2024–2026 |
| **Trade Count** | 524 | 172 | 170 | 164 | 129 |
| **Win Rate** | **34.54%** | **22.67%** | **32.94%** | **32.93%** | **32.56%** |
| **Mean Gross R** | -0.0504 R | -0.4020 R | -0.0784 R | -0.0490 R | -0.0858 R |
| **Mean Net R** | **-0.2430 R** | **-0.5042 R** | **-0.2935 R** | **-0.3012 R** | **-0.2452 R** |
| **Mean R Drag (Costs)** | 0.1926 R | 0.1022 R | 0.2151 R | 0.2522 R | 0.1594 R |
| **Realized Payoff Ratio** | **1.2795** | **1.3060** | **1.3323** | **1.4586** | **1.2335** |
| **Profit Factor (Gross)** | 0.9493 | 0.4907 | 0.8143 | 0.9022 | 0.8872 |
| **Profit Factor (Net)** | **0.7656** | **0.4287** | **0.6309** | **0.6738** | **0.7180** |
| **In-Sample Sharpe** | N/A (Full IS) | -3.0740 | -1.3083 | -1.4043 | -0.0987 |
| **Out-of-Sample Sharpe**| N/A | -1.8765 | -1.9473 | -1.2464 | -2.8942 |
| **In-Sample DSR** | 0.010765 | 0.000102 | 0.057040 | 0.049633 | 0.450196 |
| **Out-of-Sample DSR** | N/A | 0.013052 | 0.024231 | 0.161616 | 0.000786 |
| **Stop Loss Exit Share**| 60.69% | 72.09% | 61.18% | 61.59% | 63.57% |
| **Take Profit Exit Share**| 23.85% | 13.95% | 25.29% | 28.05% | 24.03% |
| **Max Hold Exit Share** | 15.46% | 13.37% | 12.94% | 10.37% | 12.40% |
| **Avg Holding Duration** | 46.7 bars | 46.9 bars | 46.9 bars | 34.7 bars | 50.0 bars |

*Note: In accordance with task governance, this table is presented for descriptive comparison only. No ranking or asset selection is inferred.*

---

## 13. IS vs OOS Descriptive Comparison

The pre-registered temporal split for Phase B1 partitioned data into In-Sample (2024-01-02 to 2025-06-30) and Out-of-Sample (2025-07-01 to dataset end):

| Metric | Combined In-Sample (IS) | Combined Out-of-Sample (OOS) | Full Period Combined |
| :--- | :--- | :--- | :--- |
| **Trading Days** | 385 days | 192 days | 577 days |
| **Total Trades** | 395 trades | 240 trades | 635 trades |
| **Win Rate** | **30.75%** | **28.33%** | **30.08%** |
| **Mean Gross R** | -0.1549 R | -0.1684 R | -0.1600 R |
| **Mean Net R** | **-0.3396 R** | **-0.3479 R** | **-0.3428 R** |
| **Mean R Drag (Costs)** | 0.1847 R | 0.1795 R | 0.1828 R |
| **Annualized Portfolio Return** | -0.0560% | -0.1890% | -0.1002% |
| **Annualized Portfolio Sharpe** | **-3.0821** | **-2.3121** | **-2.0245** |
| **Portfolio DSR** | 0.000103 | 0.003632 | 0.000007 |
| **Significance ($\ge 0.95$)** | **FAIL** | **FAIL** | **FAIL** |

### Stability Across Partitions
- Net average R was virtually identical between IS ($-0.3396\text{ R}$) and OOS ($-0.3479\text{ R}$).
- Win rates differed by only $2.42\%$ ($30.75\%$ IS vs $28.33\%$ OOS).
- The strategy demonstrated consistent negative expectancy across both halves of the testing window.

---

## 14. Temporal Stability

Analyzing performance across individual calendar years reveals uniform behavior:

### B0 Year-by-Year Performance (XAUUSD 2016–2022)

| Year | Trade Count | Win Rate | Gross P&L | Total Costs | Net P&L | Mean Gross R | Mean Net R |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **2016** (from Aug) | 32 | 37.50% | +\$3.14 | \$16.40 | -\$13.26 | -0.0416 R | -0.2437 R |
| **2017** | 77 | 27.27% | -\$32.55 | \$36.44 | -\$68.99 | -0.2646 R | -0.4566 R |
| **2018** | 75 | 36.00% | +\$23.70 | \$36.37 | -\$12.67 | -0.0826 R | -0.2722 R |
| **2019** | 90 | 41.11% | +\$37.04 | \$44.27 | -\$7.23 | +0.1105 R | -0.0784 R |
| **2020** | 85 | 36.47% | -\$58.55 | \$44.51 | -\$103.06 | +0.0733 R | -0.1405 R |
| **2021** | 84 | 35.71% | +\$30.08 | \$42.27 | -\$12.19 | -0.0042 R | -0.1972 R |
| **2022** | 81 | 28.40% | -\$51.91 | \$39.63 | -\$91.54 | -0.1578 R | -0.3503 R |
| **B0 Total** | **524** | **34.54%** | **-\$49.05** | **\$259.88** | **-\$308.93** | **-0.0504 R** | **-0.2430 R** |

In B0, **7 of 7 calendar years** produced negative net P&L and negative net R. Even in years where gross R was mildly positive (2019 at $+0.11\text{ R}$, 2020 at $+0.07\text{ R}$), transaction costs eliminated all gains and pushed net R into negative territory.

### B1 Year-by-Year Performance (Combined 2024–2026)

| Year | Trade Count | Win Rate | Mean Gross R | Mean Net R |
| :--- | :--- | :--- | :--- | :--- |
| **2024** | 261 | 30.65% | -0.1650 R | -0.3475 R |
| **2025** | 268 | 29.48% | -0.1657 R | -0.3485 R |
| **2026** (to Jul) | 106 | 30.19% | -0.1332 R | -0.3165 R |
| **B1 Total** | **635** | **30.08%** | **-0.1600 R** | **-0.3428 R** |

In B1, **3 of 3 calendar years** produced negative net R clustered tightly between $-0.316\text{ R}$ and $-0.348\text{ R}$, with win rates remaining stable around $29.5\%$ to $30.7\%$.

---

## 15. Sweep / Confirmation Descriptive Breakdown

Analyzing trades by directional orientation confirms that underperformance is symmetric across trade sides:

| Experiment | Direction | Count | Percentage | Win Rate | Mean Gross R | Mean Net R | Realized Payoff | SL Exits | TP Exits | Max Hold Exits |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **B0 (XAUUSD)** | `LONG` | 310 | 59.16% | 36.77% | +0.0039 R | **-0.1917 R** | 1.2842 | 179 (57.7%) | 80 (25.8%) | 51 (16.5%) |
| | `SHORT` | 214 | 40.84% | 31.31% | -0.1290 R | **-0.3173 R** | 1.2727 | 139 (65.0%) | 45 (21.0%) | 30 (14.0%) |
| **B1 (Combined)** | `LONG` | 316 | 49.76% | 30.70% | -0.1507 R | **-0.3327 R** | 1.3414 | 201 (63.6%) | 75 (23.7%) | 40 (12.7%) |
| | `SHORT` | 319 | 50.24% | 29.47% | -0.1691 R | **-0.3527 R** | 1.3051 | 212 (66.5%) | 69 (21.6%) | 38 (11.9%) |

### Observations on Directionality
1. **Balance in Cross-Asset B1:** LONG (316 trades, 49.8%) and SHORT (319 trades, 50.2%) entries were evenly split across the 4 canonical assets.
2. **Gold Long Bias in B0:** In B0 (2016–2022 XAUUSD), LONG trades accounted for 59.2% of signals. While LONG trades experienced a slightly higher win rate (36.77% vs 31.31%), both sides produced negative net expectancy ($-0.1917\text{ R}$ for LONG, $-0.3173\text{ R}$ for SHORT).
3. **Symmetric Expectancy Failure:** In B1, mean net R was virtually identical between LONG ($-0.3327\text{ R}$) and SHORT ($-0.3527\text{ R}$). The negative performance is not attributable to directional asymmetry.

---

## 16. Observed Mechanisms

Based strictly on empirical evidence from the 1,159 executed trades, the following mechanisms are **Observed**:

1. **Payoff Ratio Compression [Observed]:**  
   Nominal reward-to-risk of $2.00$ does not materialize in realized trading. Execution costs reduce take-profit gains to $\sim +1.78\text{ R}$ and expand stop losses to $\sim -1.19\text{ R}$, while 12.3%–15.5% timeout exits dilute the winning average to $+0.22\text{ R} - +0.42\text{ R}$. This compresses the realized payoff ratio to $\sim 1.28 - 1.32$.
2. **Win Rate / Payoff Mismatch [Observed]:**  
   At a realized payoff ratio of $1.28 - 1.32$, break-even requires an empirical win rate of $43.0\% - 43.9\%$. The observed win rate across all experiments was $30.08\% - 34.54\%$, resulting in a persistent sample deficit of $9.3\% - 13.0\%$.
3. **Transaction Cost Taxation [Observed]:**  
   Transaction drag (spread, slippage, commissions) removes an average of $0.183\text{ R}$ to $0.193\text{ R}$ on every trade. In B0, friction accounted for 84.12% of the net dollar loss. In B1 FX pairs, friction multiplied gross losses by $3\times$ to $6\times$.
4. **Time-Exit Gain Truncation [Observed]:**  
   Approximately 1 in 7 trades (12.3% to 15.5%) expires at the 144-bar limit. Although $\sim 60\% - 69\%$ of these trades close in profit, their small magnitude ($+0.22\text{ R} - +0.42\text{ R}$) fails to deliver the $2.0\text{ R}$ payout required by the strategy's expectancy model.
5. **Cross-Regime Temporal Consistency [Observed]:**  
   Negative average R was observed across all 7 calendar years in B0 (2016–2022), all 3 calendar years in B1 (2024–2026), both In-Sample and Out-of-Sample partitions, and both LONG and SHORT trade directions.

---

## 17. Plausible Interpretations

The following points represent **Plausible Interpretations** (logical hypotheses consistent with the data, but not conclusively proven):

1. **Causal Confirmation Latency [Interpretation]:**  
   Enforcing strict non-lookahead confirmation (requiring 2 closed H4 bars to confirm the Williams fractal, followed by the M5 engulfing close, entering at bar $k+1$ Open) introduces realistic market lag. By the time entry occurs, part of the mean-reversion move has already unfolded, increasing the distance to the 2R target and placing the stop loss closer to the entry price.
2. **False Breakout vs Trend Continuation [Interpretation]:**  
   Liquidity sweeps of H4 key levels frequently occur during strong momentum breakouts rather than minor fakeouts. A simple 5-minute engulfing pattern within 12 bars appears insufficient to filter out persistent multi-day trending flow.
3. **Dead-Reckoning Drift in Timeout Trades [Interpretation]:**  
   The finding that timeout trades average only 13.8%–23.9% progression toward TP after 12 hours suggests that if a reversal impulse does not reach target within the first 30–40 bars (~2.5–3.5 hours), momentum dissipates and price enters a low-volatility drift regime.

---

## 18. What the Evidence Does NOT Establish

To maintain rigorous scientific discipline, the following boundaries are explicitly stated as **Not Established**:

1. **Universal Failure [Not Established]:**  
   The evidence does NOT prove that liquidity sweep or engulfing concepts can never work under any circumstances, different timeframes, or alternative execution models.
2. **Optimal Parameter Choices [Not Established]:**  
   The evidence does NOT establish what stop buffer, target multiple, holding limit, or confirmation window would produce positive expectancy.
3. **Asset Suitability Ranking [Not Established]:**  
   The evidence does NOT prove that any single canonical asset is fundamentally superior or inferior for trading.
4. **Population Alpha [Not Established]:**  
   The findings reflect sample properties of the frozen ATHENA implementation across specific institutional datasets and cannot be generalized to unexamined asset classes or market structures.

---

## 19. Research Limitations

1. **Fixed Parameter Structure:** All 1,159 trades were executed using a single, static set of rules without adaptive thresholds.
2. **Sample Size in Temporal Sub-Windows:** While the combined 1,159-trade sample is substantial, individual asset partitions in OOS contained 47 to 75 trades due to the shorter temporal span.
3. **Execution Model Discretization:** The backtest operates on discrete M5 bar series with intrabar stop/target evaluation. Real-world continuous tick order books may exhibit minor variance in exact fill prices, though ATHENA's institutional drag models provide conservative bounds.

---

## 20. Conclusion

This failure-mechanism analysis answers the primary research question:

> *"What observable characteristics of the frozen S001 trade outcomes are associated with its observed negative performance?"*

The negative realized expectancy and risk-adjusted returns observed in B0 and B1 are associated with three compounding empirical characteristics:

1. **Realized Payoff Ratio Compression ($1.28 - 1.32$ vs nominal $2.00$):**  
   Execution costs systematically widen stop losses (averaging $-1.19\text{ R}$) and reduce target wins (averaging $+1.78\text{ R}$), while timeout exits dilute the winning trade distribution (averaging $+0.22\text{ R} - +0.42\text{ R}$).
2. **Empirical Win-Rate Deficit ($30.1\% - 34.5\%$ vs $43.0\% - 43.9\%$ break-even):**  
   Given the compressed payoff ratio of $\sim 1.30$, break-even requires a win rate of at least $\sim 43.5\%$. The empirical win rate averaged only $30.08\%$ in B1 and $34.54\%$ in B0, creating an insurmountable sample deficit of $9\%$ to $13\%$.
3. **Systematic Transaction Drag ($\sim 0.18 - 0.19\text{ R}$ per trade):**  
   Institutional friction imposes a continuous tax that accounts for 84.1% of net losses in B0 Gold and amplifies gross losses by $3\times$ to $6\times$ across FX pairs.

These characteristics were observed consistently across all 10 evaluated calendar years (2016 through 2026), both In-Sample and Out-of-Sample partitions, all 4 canonical assets, and both trade directions.

---

*Failure-mechanism analysis complete. S001 remains frozen. No optimization or strategy modification was performed. Hard stop active.*
