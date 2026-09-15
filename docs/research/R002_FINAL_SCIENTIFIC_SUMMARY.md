# ATHENA RESEARCH PROGRAM R002 — FINAL SCIENTIFIC SUMMARY
## INTRADAY SESSION VOLATILITY HIERARCHY, DIRECTIONAL PAIRWISE CONTRASTS, AND MULTI-RESOLUTION EXTREMUM CONSISTENCY

- **Program ID**: `R002`
- **Program Title**: Intraday Session Volatility Hierarchy, Directional Pairwise Contrasts, and Scale Invariance Across Asset Classes
- **Execution ID**: `R002_MODE_B_1789443213`
- **Execution Baseline Commit**: [`1619a6452af1d854eb2fe09b3f327408f305c1e9`](https://github.com/hariom-wdsadhunik/ATHENA/commit/1619a6452af1d854eb2fe09b3f327408f305c1e9)
- **Execution Mode**: `Mode B (Real Production Parquet Corpus)`
- **Independent Forensic Audit**: [`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`](file:///D:/Athena/docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md)
- **Audit Verdict**: **PASS WITH SCIENTIFIC QUALIFICATIONS**
- **Date**: 2026-09-15
- **Status**: **SCIENTIFICALLY CONCLUDED WITH QUALIFICATIONS**

---

## 1. RESEARCH QUESTION

Research Program R002 investigated whether intraday financial market session volatility follows an invariant directional hierarchy across canonical global market sessions:
- **Asian Session**: `00:00–08:00 UTC`
- **London Session**: `08:00–16:00 UTC`
- **New York Session**: `16:00–24:00 UTC`

Under ratified decision **`D-R002-01`**, three formal hypotheses were pre-specified:
1. **Contrast 1 ($L > A$)**: Realized London session range systematically exceeds Asian session range ($H1_1: \text{Median}(\Delta_{L-A}) > 0$, one-sided greater).
2. **Contrast 2 ($NY > A$)**: Realized New York session range systematically exceeds Asian session range ($H1_2: \text{Median}(\Delta_{NY-A}) > 0$, one-sided greater).
3. **Contrast 3 ($L \text{ vs } NY$)**: Realized London session range differs from New York session range ($H1_3: \text{Median}(\Delta_{L-NY}) \ne 0$, two-sided).

---

## 2. DATASET MATRIX & CRYPTOGRAPHIC INTEGRITY

Inference was executed across 14 institutional-grade MetaTrader 5 Parquet datasets spanning Precious Metals (XAUUSD) and Foreign Exchange (EURUSD, GBPUSD, USDJPY):

| Dataset ID | Symbol | TF | Category | Raw Days | Valid Triplets | Dropped Days | Parquet SHA-256 |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `DS_METALS_XAUUSD_1M_V1` | XAUUSD | 1M | Confirmatory | 2,564 | 2,455 | 109 | `7eae14a3fb81820b...` |
| `DS_METALS_XAUUSD_5M_V6` | XAUUSD | 5M | Confirmatory | 2,564 | 2,459 | 105 | `c72d1a06dea00c10...` |
| `DS_METALS_XAUUSD_15M_V5` | XAUUSD | 15M | Confirmatory | 2,564 | 2,465 | 99 | `394319e7c715dd3b...` |
| `DS_METALS_XAUUSD_1H_V5` | XAUUSD | 1H | Confirmatory | 2,564 | 2,469 | 95 | `7d8b2c5b832a97f9...` |
| `DS_FOREX_EURUSD_1M_V3` | EURUSD | 1M | Confirmatory | 612 | 603 | 9 | `9f2c46f78499477c...` |
| `DS_FOREX_EURUSD_5M_V5` | EURUSD | 5M | Confirmatory | 612 | 603 | 9 | `f2e0027976bead5f...` |
| `DS_FOREX_GBPUSD_5M_V4` | GBPUSD | 5M | Confirmatory | 581 | 572 | 9 | `b63f9f40969272ce...` |
| `DS_FOREX_GBPUSD_15M_V4` | GBPUSD | 15M | Confirmatory | 581 | 573 | 8 | `96824b9c2c781822...` |
| `DS_FOREX_GBPUSD_1H_V4` | GBPUSD | 1H | Confirmatory | 581 | 574 | 7 | `69a3024547bfe264...` |
| `DS_FOREX_USDJPY_15M_V4` | USDJPY | 15M | Confirmatory | 613 | 603 | 10 | `fde825af985d431f...` |
| `DS_FOREX_USDJPY_1H_V4` | USDJPY | 1H | Confirmatory | 613 | 604 | 9 | `484aec74a503ec56...` |
| `DS_METALS_XAUUSD_4H_V5` | XAUUSD | 4H | Secondary | 2,564 | 2,523 | 41 | `038f69a48af1c556...` |
| `DS_FOREX_GBPUSD_4H_V4` | GBPUSD | 4H | Secondary | 581 | 578 | 3 | `4dfff57fb2b01e21...` |
| `DS_FOREX_USDJPY_4H_V4` | USDJPY | 4H | Secondary | 613 | 608 | 5 | `aa4fa2883fa3832b...` |

All 14 Parquet files were cryptographically validated against `datasets/dataset_registry.yaml` (SHA-256: `37ee3a19b5046222fdaa9e0d893fd8741aa0287ffb5ba3bb0ef8faa322ba070f`).

---

## 3. CONFIRMATORY METHODOLOGY

- **Statistical Unit**: Matched daily session range triplets $D_i = \langle \text{Asian}, \text{London}, \text{NY} \rangle$ on identical calendar days (`D-R002-04`).
- **Range Normalization**: Normalized Session Range $\text{NSR} = (\text{High} - \text{Low}) / \text{Open}$ (`D-R002-02`).
- **Quality Filter**: 80% candle coverage per session (`D-R002-14`). Weekend cutoffs applied; zero synthetic imputation.
- **Inferential Test**: Paired Wilcoxon Signed-Rank Test with continuity correction and tie adjustment (`D-R002-03`).
- **Effect Size**: Standardized rank-biserial correlation $r_{\text{rb}} = (W^+ - W^-) / (W^+ + W^-) \in [-1.0, +1.0]$ (`D-R002-06`).
- **Uncertainty Estimation**: 5-day stationary block bootstrap ($B = 2,000$ resamples, seed=42) yielding BCa 95% confidence intervals (`D-R002-08`).
- **Multiplicity Governance**: Step-down Holm-Bonferroni Family-Wise Error Rate (FWER) control at $\alpha = 0.01$ across all $M = 33$ confirmatory tests (`D-R002-05`).

---

## 4. EMPIRICAL FINDINGS ($M = 33$, $\alpha = 0.01$)

The confirmatory family yielded **22 significant rejections out of 33 tests** at $p_{\text{adj}} < 0.01$:

1. **London > Asian ($H1_1$)**:
   - Rejects the null in **11 / 11 confirmatory datasets** ($100\%$ rejection rate).
   - Effect sizes are uniformly positive and substantial:
     - EURUSD: $r_{\text{rb}} \approx +0.857$, $p_{\text{adj}} = 2.68 \times 10^{-73}$
     - GBPUSD: $r_{\text{rb}} \approx +0.882$, $p_{\text{adj}} \le 1.18 \times 10^{-73}$
     - XAUUSD: $r_{\text{rb}} \approx +0.658$, $p_{\text{adj}} \le 8.58 \times 10^{-174}$
     - USDJPY: $r_{\text{rb}} \approx +0.267$, $p_{\text{adj}} \le 6.03 \times 10^{-08}$
2. **New York > Asian ($H1_2$)**:
   - Rejects the null in **9 / 11 confirmatory datasets**:
     - Significant across XAUUSD ($r_{\text{rb}} \approx +0.747, p_{\text{adj}} < 10^{-220}$), EURUSD ($r_{\text{rb}} \approx +0.787, p_{\text{adj}} < 10^{-60}$), and GBPUSD ($r_{\text{rb}} \approx +0.831, p_{\text{adj}} < 10^{-64}$).
     - Non-significant in USDJPY ($r_{\text{rb}} \approx +0.011, p_{\text{adj}} \approx 0.782$).
3. **London vs New York ($H1_3$)**:
   - Rejects the null in **6 / 11 confirmatory datasets**:
     - XAUUSD (4/4 datasets): New York dominates London ($r_{\text{rb}} \approx -0.211, p_{\text{adj}} < 10^{-17}$).
     - USDJPY (2/2 datasets): London dominates New York ($r_{\text{rb}} \approx +0.298, p_{\text{adj}} < 10^{-8}$).
     - EURUSD and GBPUSD (5 datasets): No significant directional contrast detected ($p_{\text{adj}} \in [0.012, 0.023] \ge 0.01$).

---

## 5. HIERARCHY PATTERN CLASSIFICATIONS

Per `D-R002-09`, empirical classifications were categorized:
- **EURUSD (1M, 5M)**: `dual_peak_parity` (London and NY both dominate Asia; London vs NY empirically indistinguishable at $\alpha=0.01$).
- **GBPUSD (5M, 15M, 1H)**: `dual_peak_parity` (London and NY both dominate Asia; London vs NY empirically indistinguishable at $\alpha=0.01$).
- **USDJPY (15M, 1H)**: `single_session_dominant` (Only London dominates Asia; London dominates NY; NY does not dominate Asia).
- **XAUUSD (1M, 5M, 15M, 1H)**: `ny_dominant` (Both Western sessions dominate Asia; New York dominates London: $\text{NY} > \text{London} > \text{Asian}$).

---

## 6. ROBUSTNESS GATE 1: CROSS-ASSET GENERALIZATION

- **Criterion (`D-R002-10`)**: 100% of confirmatory native timeframes for all 4 symbols must exhibit $r_{\text{rb}} > 0$ and $p_{\text{adj}} < 0.01$ for London > Asian.
- **Outcome**: **PASS (SUPPORTED WITH LIMITATION)**.
- **Score**: 4 / 4 symbols concordant (XAUUSD, EURUSD, GBPUSD, USDJPY).
- **Limitation**: Confirmed across Precious Metals and Foreign Exchange; unobserved in Equities, Fixed Income, and Cryptocurrencies.

---

## 7. ROBUSTNESS GATE 2: MULTI-RESOLUTION EXTREMUM CONSISTENCY

- **Criterion (`D-R002-11`, `D-R002-13`)**: $\ge 80\%$ native timeframe concordance per symbol.
- **Outcome**: **PASS (NON-INDEPENDENT / DIAGNOSTIC)**.
- **Score**: 100% concordance across all 4 symbols (XAU 4/4, EUR 2/2, GBP 3/3, JPY 2/2).
- **Scientific Qualification**:
  - The independent audit confirmed that session range extrema over fixed 8-hour windows are mathematically invariant under candle aggregation whenever no bars are missing:
    $$\max_{k \in \text{bars}} \text{High}_k \equiv \sup_{t \in \text{Session}} \text{High}(t), \quad \min_{k \in \text{bars}} \text{Low}_k \equiv \inf_{t \in \text{Session}} \text{Low}(t)$$
  - Consequently, Gate 2 measures **metric consistency under discretization**, not independent empirical evidence of physical market scale invariance.
  - The 11 confirmatory datasets provide 4 independent asset-level degrees of freedom.

---

## 8. ROBUSTNESS GATE 3: HISTORICAL SUB-PERIOD STATIONARITY

- **Criterion (`D-R002-08`, `D-R002-15`)**: Chronological 50/50 split after filtering; $N_{\text{era}} \ge 50$; both Era 1 and Era 2 must demonstrate $r_{\text{rb}} > 0$ and raw $p < 0.01$ for London > Asian.
- **Outcome**: **PASS (SUPPORTED WITH LIMITATION)**.
- **Score**: 11 / 11 confirmatory datasets pass.
- **Limitation**: Demonstrated stationarity is bounded by the available multi-year window (~2.5 years for FX, ~10 years for Metals); secular regime changes outside this window are untested.

---

## 9. ROBUSTNESS GATE 4: MACRO VOLATILITY REGIMES

- **Criterion (`D-R002-16`)**: Partition days into Low, Mid, High ATR(14) terciles using causal Lag-1 daily ATR; $N_{\text{tercile}} \ge 30$; $r_{\text{rb}} > 0$ across all 3 terciles for London > Asian.
- **Outcome**: **PASS (SUPPORTED WITH LIMITATION)**.
- **Score**: 11 / 11 confirmatory datasets pass.
- **Limitation**: Terciles are sample-relative, not absolute volatility thresholds.

---

## 10. SECONDARY 4H EXPLORATORY RESULTS ($M = 9$)

The 3 4H datasets (`XAUUSD_4H`, `GBPUSD_4H`, `USDJPY_4H`) provide 2 bars per session and were quarantined from the confirmatory Holm family:
- **Findings**: Directionally consistent with lower-resolution datasets (XAU $r_{\text{rb}} = +0.640$, GBP $r_{\text{rb}} = +0.882$, JPY $r_{\text{rb}} = +0.257$ for London > Asian).
- **Status**: **EXPLORATORY SECONDARY EVIDENCE**.
- **Qualification**: Directionally consistent, but does **not** constitute confirmatory proof of macro-scale invariance.

---

## 11. SCIENTIFIC LIMITATIONS

1. **Observational Bounds**: NSR measures price dispersion; it does not incorporate execution slippage, spreads, or liquidity.
2. **Pseudo-Replication Across Timeframes**: Multi-resolution datasets for the same asset evaluate identical 8-hour extrema.
3. **Absence of Proof of Equality**: Pattern 3 (`dual_peak_parity`) reflects empirical indistinguishability under the sample, not mathematical equality.
4. **ATR Day-0 Boundary Condition (DEF-R002-04)**: Day $i=0$ ATR fallback uses $TR_0$ contemporaneously (< 0.2% of sample).

---

## 12. SCIENTIFIC CLAIM FIREWALL

```
+-----------------------------------------------------------------------------+
|                          SCIENTIFIC CLAIM FIREWALL                          |
+-----------------------------------------------------------------------------+
| SUPPORTED CLAIMS:                                                           |
| [X] London session realized volatility systematically exceeds Asian session |
|     volatility across all 11 confirmatory datasets and 4/4 symbols.         |
| [X] New York session realized volatility systematically exceeds Asian       |
|     session volatility in XAUUSD, EURUSD, and GBPUSD.                       |
| [X] Cross-asset generalization is supported across Precious Metals and FX.  |
| [X] Historical stability is supported within the observed data window.      |
| [X] Positive London > Asian relationship holds across ATR(14) terciles.     |
| [X] Multi-resolution extremum consistency holds under candle aggregation.   |
+-----------------------------------------------------------------------------+
| STRICTLY UNTESTED / OUT OF SCOPE CLAIMS:                                    |
| [!] Trading Strategy Profitability or Commercial Alpha                      |
| [!] Directional Return Predictability or Martingale Violation               |
| [!] Market Efficiency or Random-Walk Rejection                              |
| [!] Causal Explanations of Participant / Liquidity Dynamics                 |
| [!] Universal Market Invariance Beyond Tested Assets                        |
+-----------------------------------------------------------------------------+
```

---

## 13. REPRODUCIBILITY EVIDENCE

- Complete deterministic reproduction of all 33 test statistics, $p$-values, Holm adjustments, and bootstrap intervals using `seed=42`.
- All 14 intermediate datasets checkpointed in `artifacts/r002_mode_b_checkpoints/*.json`.
- Full independent post-execution recomputation from raw Parquet files yielded zero discrepancies.

---

## 14. INDEPENDENT AUDIT VERDICT

- **Audit Document**: `docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`
- **Verdict**: **PASS WITH SCIENTIFIC QUALIFICATIONS**
- **Justification**: Code and data integrity verified without defect; numerical replication exact; scientific qualifications applied to multi-resolution pseudo-replication and claim scope.

---

## 15. FUTURE METHODOLOGY IMPROVEMENTS

1. **Pre-Sample ATR Warm-Up**: Future research programs should initialize causal Lag-1 ATR using a dedicated pre-sample window of at least 14 days rather than falling back to $TR_0$ on Day 0.
2. **True Scale Invariance Metrics**: To evaluate physical scale invariance, future studies should analyze scale-dependent estimators (e.g., realized variance at step $\Delta t$, Hurst exponents) rather than fixed-window session extrema.
3. **Asset Universe Expansion**: Expand confirmatory evaluation to Equities (e.g., S&P 500, DAX) and Energy commodities (e.g., WTI Crude) to test broader market universality.

---

## 16. FINAL SCIENTIFIC CONCLUSION

ATHENA Research Program R002 successfully resolved the directional ambiguity of R001 omnibus findings. The empirical evidence demonstrates that realized intraday session volatility expands substantially during Western trading hours relative to the Asian baseline in liquid Precious Metals and Foreign Exchange markets.

With all 16 ratified governance decisions upheld, independent numerical replication verified, and methodological qualifications formally recorded, **Research Program R002 is SCIENTIFICALLY CONCLUDED**.

---
*End of Final Scientific Summary.*
