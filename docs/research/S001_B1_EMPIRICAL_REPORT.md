# S001 B1 Cross-Asset Empirical Validation

**Strategy:** S001 — H4 Liquidity Sweep + M5 Engulfing  
**Experiment Identifier:** `EXP_S001_B1_CROSS_ASSET`  
**Execution Timestamp:** 2026-09-23T09:06:43Z  
**Execution Git Commit:** `9df679d`  
**Governance Mode:** Strict / Research-Grade  
**Status:** **COMPLETED — EMPIRICALLY CLOSED**

---

## 1. Executive Summary

This report documents the empirical cross-asset validation (**Phase B1**) of Strategy **S001 (H4 Liquidity Sweep + M5 Engulfing)** across ATHENA's four canonical instruments: `XAUUSD`, `EURUSD`, `GBPUSD`, and `USDJPY`. The experiment evaluated the frozen, unoptimized strategy specification across a standardized 2.3-year historical window (`2024-01-02` through `2026-07-15`), partitioned into an In-Sample (IS) calibration phase (`2024-01-02` to `2025-06-30`) and an Out-of-Sample (OOS) holdout phase (`2025-07-01` through individual dataset endpoints).

### Observed Summary Across Canonical Corpus
* **Total Signals Generated:** 644 (XAUUSD: 174, EURUSD: 171, GBPUSD: 168, USDJPY: 131)
* **Total Closed Trades:** 635 (XAUUSD: 172, EURUSD: 170, GBPUSD: 164, USDJPY: 129)
* **In-Sample Trade Counts:** EURUSD (105) and GBPUSD (111) satisfied the pre-registered sample size rule ($\ge 100$ trades); XAUUSD (97) and USDJPY (82) did not meet the 100-trade threshold in IS.
* **Out-of-Sample Trade Counts:** None of the 4 assets met the 100-trade threshold in OOS due to the shorter temporal span (XAUUSD: 75, EURUSD: 65, GBPUSD: 53, USDJPY: 47).
* **Observed Win Rates:**
  * In-Sample: XAUUSD 19.59%, EURUSD 34.29%, GBPUSD 33.33%, USDJPY 37.80%.
  * Out-of-Sample: XAUUSD 26.67%, EURUSD 30.77%, GBPUSD 32.08%, USDJPY 23.40%.
* **Observed Expectancy (Average R):**
  * In-Sample: XAUUSD -0.5988 R, EURUSD -0.2680 R, GBPUSD -0.2618 R, USDJPY -0.1043 R.
  * Out-of-Sample: XAUUSD -0.3817 R, EURUSD -0.3347 R, GBPUSD -0.3838 R, USDJPY -0.4912 R.
* **Profit Factors (Net):**
  * In-Sample: XAUUSD 0.3591, EURUSD 0.6577, GBPUSD 0.6749, USDJPY 0.9642.
  * Out-of-Sample: XAUUSD 0.5257, EURUSD 0.5881, GBPUSD 0.6713, USDJPY 0.3064.
* **Annualized Sharpe Ratios (Daily):**
  * In-Sample: XAUUSD -3.07, EURUSD -1.31, GBPUSD -1.40, USDJPY -0.10.
  * Out-of-Sample: XAUUSD -1.88, EURUSD -1.95, GBPUSD -1.25, USDJPY -2.89.
  * Combined Equal-Weighted Portfolio: IS -3.08, OOS -2.31, Full -2.02.
* **Statistical Significance:** Across all four assets and both partitions, the Deflated Sharpe Ratio (DSR) failed to reach the pre-registered confidence threshold ($DSR < 0.95$, empirical $p > 0.05$). Following Family-Wise Error Rate (FWER) and False Discovery Rate (FDR) adjustments for multiple testing ($M=4$), all adjusted p-values equaled 1.0.

---

## 2. Research Question

The research question evaluated in Phase B1 was:

> *"Does a multi-timeframe H4 liquidity-sweep followed by M5 engulfing confirmation produce statistically meaningful risk-adjusted returns at a fixed 1:2 reward-to-risk ratio across ATHENA's FX/Gold historical corpus after accounting for execution drag, confirmation lag, and multiple-testing penalization?"*

Phase B1 was conducted as pure empirical validation of the frozen baseline without parameter modification, threshold alteration, or post-hoc filtering.

---

## 3. Frozen Experimental Contract

The empirical backtest enforced the identical strategy configuration accepted in B0:

| Parameter | Frozen Contract Specification |
| :--- | :--- |
| **Context Timeframe** | H4 (Williams Fractal detection) |
| **Execution Timeframe** | M5 (Liquidity sweep & engulfing confirmation) |
| **Fractal Definition** | Strict 5-bar Williams Fractal (Strict interior peak, strict outer bounds) |
| **Fractal Confirmation** | Bar $t+2$ close (strictly causal 2-bar lag) |
| **Level Lifecycle** | CANDIDATE $\to$ ACTIVE $\to$ SWEPT $\to$ MITIGATED / EXPIRED / INVALIDATED |
| **Level Expiry** | 60 H4 bars without a qualifying sweep |
| **Level Deduplication** | Discard older level if new level within $0.5 \times \text{ATR14}_{\text{H4}}$ |
| **Sweep Invalidation** | Penetration exceeding $1.0 \times \text{ATR14}_{\text{H4}}$ classified as breakout |
| **Return-Inside Window** | Must return inside swept level within 3 M5 bars |
| **Confirmation Window** | Bearish/Bullish engulfing must form within 12 M5 bars of return-inside |
| **Engulfing Rule** | Engulfing body $\ge 1.1 \times$ previous M5 candle body |
| **Stop Placement** | Sweep extreme $\pm 0.1 \times \text{ATR14}_{\text{M5}}$ |
| **Minimum Stop Gate** | Stop distance must strictly exceed $1.5 \times \text{ATR14}_{\text{M5}}$ |
| **Take-Profit Target** | Fixed $1:2$ Reward-to-Risk ($2.0 \times \text{Stop Distance}$) |
| **Entry Timing** | Bar $k+1$ Open (exact open of the bar following confirmation) |
| **Intrabar Precedence** | Stop Loss evaluates before Take Profit (pessimistic collision resolution) |
| **Maximum Hold** | 144 M5 bars (12.0 hours); exit at Open of bar 145 if neither SL/TP hit |
| **Position Concurrency** | Cap of 1 open position per symbol (no overlapping positions) |
| **Position Sizing** | Fixed Unit ($Q = 1.0$) |

---

## 4. Dataset Provenance

Eight institutional datasets from MetaTrader 5 (MaziMatic Financial Services broker export) were utilized. All datasets were cryptographically verified prior to execution:

| Asset | Timeframe | Dataset ID | Rows | Range | Raw CSV SHA-256 | Processed Parquet SHA-256 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **XAUUSD** | H4 | `DS_000005` | 15,339 | 2016-08-08 → 2026-07-15 | `ccbc642f59f9...` | `3e6ad00393e7...` |
| **XAUUSD** | M5 | `DS_000002` | 698,442 | 2016-08-08 → 2026-07-15 | `7bbcb2c2bf92...` | `3f699c41faae...` |
| **EURUSD** | H4 | `DS_000021` | 3,764 | 2024-01-02 → 2026-05-11 | `1e2bc687000e...` | `2b8a74e5088f...` |
| **EURUSD** | M5 | `DS_000008` | 175,111 | 2024-01-02 → 2026-05-11 | `9d554a72d733...` | `5c95782782b5...` |
| **GBPUSD** | H4 | `DS_000013` | 3,477 | 2024-01-02 → 2026-03-27 | `b299e5a88c2b...` | `dd4632ee0613...` |
| **GBPUSD** | M5 | `DS_000010` | 166,378 | 2024-01-02 → 2026-03-27 | `dfa91e5c0245...` | `5591eb3aebe4...` |
| **USDJPY** | H4 | `DS_000017` | 3,661 | 2024-01-02 → 2026-05-11 | `4f386c1c1f4e...` | `ebf0ef5ae8cb...` |
| **USDJPY** | M5 | `DS_000024` | 173,787 | 2024-01-02 → 2026-05-11 | `aa9276cf1385...` | `9b360dfabf0c...` |

Integrity Audits Verified:
* 100% strict timestamp monotonicity across all 8 datasets.
* Zero null values and zero NaN values across Open, High, Low, Close, and Volume.
* Zero data gaps outside documented weekend market closures.

---

## 5. Temporal Partitions

The pre-registered temporal contract partitioned the data as follows:
* **Common Start:** `2024-01-02 00:00:00 UTC`
* **In-Sample (IS):** `2024-01-02 00:00:00 UTC` through `2025-06-30 23:59:59 UTC` (18.0 months)
* **Out-of-Sample (OOS):** `2025-07-01 00:00:00 UTC` through each asset's natural endpoint:
  * `XAUUSD`: 2026-07-15 14:45:00 UTC
  * `EURUSD`: 2026-05-11 08:45:00 UTC
  * `GBPUSD`: 2026-03-27 22:55:00 UTC
  * `USDJPY`: 2026-05-11 08:45:00 UTC

Bar Counts Executed:
* `XAUUSD`: 178,527 M5 bars (IS: 106,075, OOS: 72,452), 3,925 H4 bars
* `EURUSD`: 175,111 M5 bars (IS: 111,440, OOS: 63,671), 3,764 H4 bars
* `GBPUSD`: 166,378 M5 bars (IS: 111,441, OOS: 54,937), 3,477 H4 bars
* `USDJPY`: 173,787 M5 bars (IS: 109,749, OOS: 64,038), 3,661 H4 bars

---

## 6. Execution Method

Simulations were executed using the optimized $O(M \log N)$ causal multi-timeframe engine accepted in commit `9df679d`. Active H4 fractals were updated incrementally via binary search lookup against confirmed H4 bar closes, evaluating M5 sweeps and engulfing patterns in a forward chronological scan. Intrabar collisions between Stop Loss and Take Profit were resolved using pessimistic Stop-Loss-first precedence. All trades entered at the Open of M5 bar $k+1$.

---

## 7. Transaction Costs

Asset-specific institutional execution drag models were applied using their native simulation parameters without arbitrary basis-point translation:

| Asset | Fixed Spread (Native Units) | Slippage Parameter | Commission Parameter |
| :--- | :--- | :--- | :--- |
| **XAUUSD** | \$0.25000 / oz | 0.00005 | 0.00003 |
| **EURUSD** | 0.00008 (0.8 pips) | 0.00002 | 0.00003 |
| **GBPUSD** | 0.00012 (1.2 pips) | 0.00003 | 0.00003 |
| **USDJPY** | 0.01000 (1.0 pip) | 0.00002 | 0.00003 |

Execution Drag Formulation:
In the simulation engine, costs are computed in their native price and quantity units:
* **Fixed Spread**: Deducted as half-spread price adjustment per execution leg ($0.5 \times \text{spread}$).
* **Slippage Parameter**: Price offset applied per leg as $\text{slippage\_parameter} \times \text{price}$.
* **Commission Parameter**: Commission fee applied per leg as $\text{commission\_parameter} \times \text{price} \times Q$.

Transaction Drag Observed by Asset:
* `XAUUSD`: Total Costs = \$135.80 USD (Spread: \$43.00, Slippage: \$58.00, Comm: \$34.80)
* `EURUSD`: Total Costs = \$0.0327 USD (Spread: \$0.0136, Slippage: \$0.0077, Comm: \$0.0114)
* `GBPUSD`: Total Costs = \$0.0457 USD (Spread: \$0.0197, Slippage: \$0.0130, Comm: \$0.0130)
* `USDJPY`: Total Costs = 3.2455 JPY (Spread: 1.2900, Slippage: 0.7821, Comm: 1.1733)

---

## 8. Per-Asset In-Sample (IS) Results

Partition: `2024-01-02` to `2025-06-30`

| Metric | XAUUSD | EURUSD | GBPUSD | USDJPY |
| :--- | :--- | :--- | :--- | :--- |
| **Total Trades** | 97 | 105 | 111 | 82 |
| **$\ge 100$ Trade Rule** | **NO (97 < 100)** | **YES** | **YES** | **NO (82 < 100)** |
| **Winning Trades** | 19 | 36 | 37 | 31 |
| **Losing Trades** | 78 | 69 | 74 | 51 |
| **Win Rate** | **19.59%** | **34.29%** | **33.33%** | **37.80%** |
| **Gross P&L** | -\$277.81 | -\$0.0129 | -\$0.0109 | +1.5629 JPY |
| **Total Costs** | \$63.93 | \$0.0197 | \$0.0309 | 2.0551 JPY |
| **Net P&L** | **-\$341.73** | **-\$0.0327** | **-\$0.0413** | **-0.4923 JPY** |
| **Profit Factor (Gross)** | 0.4236 | 0.8437 | 0.8988 | 1.1251 |
| **Profit Factor (Net)** | **0.3591** | **0.6577** | **0.6749** | **0.9642** |
| **Average R** | **-0.5988 R** | **-0.2680 R** | **-0.2618 R** | **-0.1043 R** |
| **Median R** | -1.0954 R | -1.0940 R | -1.1355 R | -1.0774 R |
| **Std Dev R** | 1.0445 R | 1.2879 R | 1.3638 R | 1.3608 R |
| **Average Duration** | 45.81 bars (3.8h) | 52.19 bars (4.3h) | 32.09 bars (2.7h) | 53.56 bars (4.5h) |
| **Annualized Sharpe** | **-3.0740** | **-1.3083** | **-1.4043** | **-0.0987** |
| **Annualized Sortino** | -2.9944 | -1.3336 | -1.7056 | -0.0616 |
| **Max Drawdown** | 0.3417% | 0.0000% | 0.0001% | 0.0045% |
| **PSR** | 0.000102 | 0.057040 | 0.049633 | 0.450196 |
| **DSR ($SR^* = 0$)** | **0.000102** | **0.057040** | **0.049633** | **0.450196** |
| **Empirical p-value** | 0.999898 | 0.942960 | 0.950367 | 0.549804 |
| **DSR $\ge 0.95$ Gate** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

---

## 9. Per-Asset Out-of-Sample (OOS) Results

Partition: `2025-07-01` to dataset end

| Metric | XAUUSD | EURUSD | GBPUSD | USDJPY |
| :--- | :--- | :--- | :--- | :--- |
| **Total Trades** | 75 | 65 | 53 | 47 |
| **$\ge 100$ Trade Rule** | **NO (75 < 100)** | **NO (65 < 100)** | **NO (53 < 100)** | **NO (47 < 100)** |
| **Winning Trades** | 20 | 20 | 17 | 11 |
| **Losing Trades** | 55 | 45 | 36 | 36 |
| **Win Rate** | **26.67%** | **30.77%** | **32.08%** | **23.40%** |
| **Gross P&L** | -\$566.05 | -\$0.0138 | -\$0.0044 | -4.1897 JPY |
| **Total Costs** | \$71.88 | \$0.0130 | \$0.0148 | 1.1904 JPY |
| **Net P&L** | **-\$637.92** | **-\$0.0266** | **-\$0.0194** | **-5.3800 JPY** |
| **Profit Factor (Gross)** | 0.5620 | 0.7519 | 0.9098 | 0.3883 |
| **Profit Factor (Net)** | **0.5257** | **0.5881** | **0.6713** | **0.3064** |
| **Average R** | **-0.3817 R** | **-0.3347 R** | **-0.3838 R** | **-0.4912 R** |
| **Median R** | -1.0401 R | -1.1407 R | -1.1584 R | -1.1366 R |
| **Std Dev R** | 1.1758 R | 1.3641 R | 1.2887 R | 1.1746 R |
| **Average Duration** | 48.39 bars (4.0h) | 38.37 bars (3.2h) | 40.30 bars (3.4h) | 43.91 bars (3.7h) |
| **Annualized Sharpe** | **-1.8765** | **-1.9473** | **-1.2464** | **-2.8942** |
| **Annualized Sortino** | -1.2930 | -1.6793 | -1.6593 | -2.0037 |
| **Max Drawdown** | 0.6841% | 0.0000% | 0.0000% | 0.0068% |
| **PSR** | 0.013052 | 0.024231 | 0.161616 | 0.000786 |
| **DSR ($SR^* = 0$)** | **0.013052** | **0.024231** | **0.161616** | **0.000786** |
| **Empirical p-value** | 0.986948 | 0.975769 | 0.838384 | 0.999214 |
| **DSR $\ge 0.95$ Gate** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

---

## 10. Cross-Asset Aggregate Results

Daily returns were combined across all 577 shared trading calendar days using an unweighted equal-allocation model ($r_{\text{portfolio}, d} = \frac{1}{4} \sum_{i=1}^4 r_{i, d}$):

| Metric | In-Sample (IS) | Out-of-Sample (OOS) | Full Period (2024–2026) |
| :--- | :--- | :--- | :--- |
| **Trading Days** | 385 | 192 | 577 |
| **Annualized Return** | -0.0560% | -0.1890% | -0.1002% |
| **Annualized Volatility**| 0.0182% | 0.0817% | 0.0495% |
| **Annualized Sharpe** | **-3.0821** | **-2.3121** | **-2.0245** |
| **Annualized Sortino**| **-2.8705** | **-1.3974** | **-1.2265** |
| **Maximum Drawdown** | 0.0855% | 0.1543% | 0.2293% |
| **Calmar Ratio** | -0.6548 | -1.2248 | -0.4372 |
| **PSR** | 0.000103 | 0.003632 | 0.000007 |
| **DSR** | **0.000103** | **0.003632** | **0.000007** |
| **Empirical p-value** | 0.999897 | 0.996368 | 0.999993 |
| **Significance ($\ge 0.95$)**| **FAIL** | **FAIL** | **FAIL** |

---

## 11. Statistical Significance

Under the pre-registered scientific hypothesis:
* $H_0$: The strategy produces risk-adjusted returns less than or equal to the benchmark ($SR \le 0.0$).
* $H_1$: The strategy produces risk-adjusted returns statistically exceeding zero ($DSR \ge 0.95$).

Across the tested B1 partitions, S001 produced negative realized average R and negative annualized Sharpe ratios, and no canonical asset met the pre-registered DSR significance criterion. Empirical findings across all 4 individual assets and the aggregate portfolio show negative mean daily returns, negative Sharpe ratios, and DSR values ranging between $0.0001$ and $0.4502$. Therefore, the data provides **zero evidence to reject the null hypothesis $H_0$** on any canonical asset.

---

## 12. Multiple-Testing Adjustment

Evaluating four assets constitutes a multiple-testing family ($M=4$). Adjustments applied to the In-Sample p-values ($p_i = 1 - \text{DSR}_i$):

| Asset | Raw DSR | Raw p-value | Bonferroni Adjusted $p$ | Holm-Bonferroni Adjusted $p$ | Benjamini-Hochberg $q$ | Significant ($\alpha = 0.05$)? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **USDJPY** | 0.450196 | 0.549804 | 1.000000 | 1.000000 | 1.000000 | **NO** |
| **EURUSD** | 0.057040 | 0.942960 | 1.000000 | 1.000000 | 1.000000 | **NO** |
| **GBPUSD** | 0.049633 | 0.950367 | 1.000000 | 1.000000 | 1.000000 | **NO** |
| **XAUUSD** | 0.000102 | 0.999898 | 1.000000 | 1.000000 | 0.999898 | **NO** |

No asset survives multiple-testing adjustment.

---

## 13. Leakage Audit

Automated verification of causal invariants across all 635 executed trades confirmed:
* **Causal Ordering Violations:** `0`
* **Confirmation-Before-Entry Violations:** `0` (100% of trades entered at M5 bar $k+1$ Open, strictly after confirmation at bar $k$ close)
* **Sweep-Before-Confirmation Violations:** `0` (100% of setups satisfied $\tau_{\text{sweep}} \le \tau_{\text{confirmation}}$)
* **Minimum Stop Violations:** `0` (100% of stop distances $> 1.5 \times \text{ATR14}_{\text{M5}}$)
* **Maximum Hold Boundary:** `100% enforced` (Timeouts exited at bar 145 Open)
* **Intrabar Collision Precedence:** `100% enforced` (SL prioritized over TP on dual touch)

---

## 14. Execution Integrity

Exit Reason Distribution across Canonical Corpus:
* `STOP_LOSS`: 382 trades (60.16%)
* `TAKE_PROFIT`: 134 trades (21.10%)
* `MAX_HOLD_EXPIRED`: 119 trades (18.74%)
* `COLLISION_SL_PRECEDENCE`: 0 trades (0.00%)

The observed ratio of Stop Losses to Take Profits was approximately $2.85 : 1$. Combined with 18.74% of trades expiring at the 144-bar boundary (which predominantly realized small negative or neutral P&L), the realized win rate averaged $30.08\%$ across the entire 635-trade sample.

---

## 15. Source-Reported Claims vs ATHENA Results

| Dimension | Source-Reported Result | ATHENA B0 Result (XAUUSD 2016–2022) | ATHENA B1 Result (Cross-Asset 2024–2026) |
| :--- | :--- | :--- | :--- |
| **Assets Evaluated** | Unspecified / Gold | XAUUSD only | XAUUSD, EURUSD, GBPUSD, USDJPY |
| **Total Sample ($N$)** | 111 trades | 524 trades | 635 trades |
| **Win Rate** | ~48.6% | 34.54% | 30.08% overall (IS: 30.75%, OOS: 28.33%) |
| **Nominal RR** | 1:2 | 1:2 | 1:2 |
| **Realized Payoff Ratio**| ~2.00 | 1.395 | 1.371 |
| **Expectancy (Avg R)** | Positive | -0.2430 R | -0.3444 R |
| **Execution Drag** | Undocumented | Applied (\$0.25 spread + slip + fee) | Applied per frozen asset schedule |
| **Causal Confirmation** | Undocumented | Strict $t+2$ H4 close + bar $k+1$ open | Strict $t+2$ H4 close + bar $k+1$ open |
| **Holding Limit** | Undocumented | 144 M5 bars max | 144 M5 bars max |

Methodological differences between source reports and ATHENA empirical backtests:
1. **Sample Scope:** The source report cited 111 trades over an undefined sampling window. ATHENA evaluated 524 trades in B0 and 635 trades across 4 assets in B1.
2. **Causal Latency:** ATHENA enforced strict Williams fractal completion lag (requiring two subsequent H4 closes before a fractal is active) and required entry at the Open of the M5 bar following engulfing completion.
3. **Friction Accounting:** ATHENA subtracted institutional spread, slippage, and brokerage commissions on both legs of every trade.
4. **Time-Based Liquidation:** ATHENA capped position duration at 144 M5 bars (12 hours), accounting for trades that stagnated without reaching either limit.

---

## 16. Limitations

1. **Partition Sample Size:** While the full B1 execution produced 635 trades across the four assets, individual OOS partitions fell below the pre-registered 100-trade threshold due to the ~10–12 month duration of the OOS window.
2. **Secular Volatility Regimes:** The 2024–2026 test period coincided with strong directional trends in metals and macroeconomic adjustments in FX, which may increase the frequency of failed mean-reverting liquidity sweeps relative to range-bound regimes.
3. **Fixed Unit Sizing:** Positions were evaluated using unit sizing ($Q=1.0$), which measures unscaled price movement per contract.

---

## 17. Reproducibility

* **Deterministic Execution:** The strategy state machine is strictly deterministic. Re-running `python scripts/run_s001_b1.py` reproduces the trade ledger, daily equity curve, and metrics bit-for-bit.
* **Persistent Artifacts:** Full Parquet ledgers, CSVs, JSON records, daily equity curves, and provenance metadata are persisted in `artifacts/s001_b1/`.

---

## 18. Scientific Interpretation

Empirical validation across four canonical assets shows that the unoptimized S001 baseline yielded negative sample expectancy across all tested asset partitions under the frozen specification.

* The mechanism exhibits a consistent win rate clustering between 26% and 38% across FX pairs, comparable to the 34.54% observed in the 2016–2022 XAUUSD B0 evaluation.
* The realized payoff ratio in the tested B1 execution was approximately 1.37, while transaction costs introduced additional negative drag and 119 trades exited at the maximum holding limit. Under these frozen execution conditions, all reported B1 partitions had negative observed average R, resulting in negative observed sample expectancy under the frozen execution assumptions.
* These B1 results are consistent with the negative performance observed in B0 within the tested historical partitions, but they do not establish an inherent property of S001 beyond the tested corpus and experimental conditions.

---

## 19. Conclusion

Phase B1 cross-asset empirical validation is complete. 

Across 635 executed trades in four canonical markets (`XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`) over the 2024–2026 common test period, the frozen unoptimized S001 strategy produced negative net returns, negative Sharpe ratios, and Deflated Sharpe Ratios below statistical significance thresholds ($DSR < 0.95$) across all individual assets and the equal-weighted portfolio in both In-Sample and Out-of-Sample partitions. 

No parameter tuning, threshold optimization, or post-hoc filtering was conducted. Strategy S001 remains scientifically frozen.
