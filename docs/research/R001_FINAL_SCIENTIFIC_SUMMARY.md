# R001 — Final Scientific Summary
**Program ID:** `R001`  
**Program Title:** Intraday Market Session Structure & Regime Dynamics  
**Execution Mode:** `MODE_B` (Empirical Real-Corpus Execution)  
**Authorized Commit:** `95f8425724f42efebb449e83b7d10d499b6508e0`  
**Independent Audit Status:** `PASS WITH SCIENTIFIC QUALIFICATIONS` (see [`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`](file:///D:/Athena/docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md))  
**Scientific Verdict:** Methodologically Closed, Empirically Complete, Ratified with Qualifications  

---

## Research Question

The frozen R001 research program investigated:
> *"Do predefined UTC analytical session windows (Asian: 00:00–08:00 UTC, London: 08:00–16:00 UTC, New York: 16:00–24:00 UTC) exhibit statistically and practically significant differences in intraday market behavior when controlling for intra-day trading-day blocking structure, and are those differences robust across symbols, timeframes, historical periods, and volatility regimes?"*

---

## Corpus

The empirical study operated exclusively on 14 eligible, registered intraday historical Parquet datasets across 4 asset classes/symbols:

- **XAUUSD (Metals / Gold, 10-Year Span: 2016-08-08 → 2026-07-15, 2,564 Trading Days each)**:
  - `DS_METALS_XAUUSD_1M_V1` (1M)
  - `DS_METALS_XAUUSD_5M_V6` (5M)
  - `DS_METALS_XAUUSD_15M_V5` (15M)
  - `DS_METALS_XAUUSD_1H_V5` (1H)
  - `DS_METALS_XAUUSD_4H_V5` (4H)
- **EURUSD (Forex, 2.3-Year Span: 2024-01-02 → 2026-05-11, 612 Trading Days each)**:
  - `DS_FOREX_EURUSD_1M_V3` (1M)
  - `DS_FOREX_EURUSD_5M_V5` (5M)
- **GBPUSD (Forex, 2.3-Year Span: 2024-01-02 → 2026-03-27, 581 Trading Days each)**:
  - `DS_FOREX_GBPUSD_5M_V4` (5M)
  - `DS_FOREX_GBPUSD_15M_V4` (15M)
  - `DS_FOREX_GBPUSD_1H_V4` (1H)
  - `DS_FOREX_GBPUSD_4H_V4` (4H)
- **USDJPY (Forex, 2.3-Year Span: 2024-01-02 → 2026-05-11, 613 Trading Days each)**:
  - `DS_FOREX_USDJPY_15M_V4` (15M)
  - `DS_FOREX_USDJPY_1H_V4` (1H)
  - `DS_FOREX_USDJPY_4H_V4` (4H)

*All 14 Parquet files were verified bit-for-bit against registered SHA-256 hashes (14/14 exact matches). Zero external APIs were called; zero synthetic fallback was used.*

---

## Confirmatory Findings (Family A, $M=70$, Holm-Bonferroni FWER $\alpha=0.01$)

Family A evaluated 70 pre-registered primary hypothesis units ($14 \text{ Datasets} \times 5 \text{ Hypotheses}$) under global family-wise error rate control.

### H1: Session Volatility Rank Heterogeneity
- **Empirical Status**: **`SUPPORTED WITH LIMITATION`**
- **Decision Framework Verdict**: **`MODERATE EVIDENCE`**
- **Evidence**:
  - **14 / 14 Family A units statistically significant** under global Holm-Bonferroni step-down ($p_{\text{adj}} \in [2.36 \times 10^{-277}, 7.72 \times 10^{-8}]$).
  - Effect size (Kendall's $W$): XAUUSD $\approx 0.25$, EURUSD $\approx 0.38$, GBPUSD $\approx 0.44$, USDJPY $\approx 0.033$. 95% BCa bootstrap confidence intervals strictly exclude zero across all datasets.
  - Robustness: Passes Gate 3 (Temporal Stability: 85.7% pass rate) and Gate 4 (Volatility Regime Stability: 100.0% pass rate).
  - **Limitation**: Gates 1 (Symbol Generalization) and 2 (Timeframe Scale Stability) returned `NOT_EVALUABLE` due to the non-directional nature of the omnibus Friedman statistic $\chi^2_F$. The ratified framework caps the verdict at `MODERATE EVIDENCE` (passes exactly 2 gates).

### H2: Session Directional Efficiency (SDER)
- **Empirical Status**: **`NO EVIDENCE`**
- **Decision Framework Verdict**: **`NO EVIDENCE`**
- **Evidence**:
  - **0 / 14 units statistically significant** under global Holm-Bonferroni step-down ($p_{\text{adj}} \in [0.6705, 1.0000]$).
  - Matched SDER triplets across Asian, London, and New York windows fail to reject the null hypothesis of equal directional efficiency.
  - Robustness: Passes 0 / 4 gates.

### H3: Intra-Session Price Reversals
- **Empirical Status**: **`NO EVIDENCE`**
- **Decision Framework Verdict**: **`NO EVIDENCE`**
- **Evidence**:
  - **0 / 14 units statistically significant** under global Holm-Bonferroni step-down ($p_{\text{adj}} \in [0.8500, 1.0000]$).
  - Binary reversal frequencies across sessions fail to reject the null hypothesis of equal proportions.
  - Robustness: Passes 0 / 4 gates.

### H4: Breakout Frequency Across Sessions
- **Empirical Status**: **`SUPPORTED WITH LIMITATION (Gold-Specific)`**
- **Decision Framework Verdict**: **`NO EVIDENCE` (Overall Framework)**
- **Evidence**:
  - **5 / 14 units statistically significant** after global Holm-Bonferroni correction.
  - **Gold Concentration**: All 5 significant units are in XAUUSD ($p = 1.83 \times 10^{-25}$, $p_{\text{adj}} = 1.08 \times 10^{-23} < 0.01$). London breakout rates differ systematically from New York in Gold.
  - **Forex Non-Significance**: None of the 9 FX datasets survive global Holm step-down ($p_{\text{adj}} \in [0.0418, 1.0000] > 0.01$).
  - **Robustness Limitation**: Fails Gate 3 (Temporal Stability: 0/14 passing) and Gate 4 (Volatility Stability: 2/14 passing). The breakout rate difference in Gold is temporally variable and regime-sensitive.

### H5: Post-Breakout Expansion Ratio (PBER)
- **Empirical Status**: **`INSUFFICIENT DATA`**
- **Decision Framework Verdict**: **`NO EVIDENCE`**
- **Evidence**:
  - **14 / 14 units classified as `INSUFFICIENT_DATA`**.
  - Insufficient qualifying breakout-expansion observations were available under the strict pre-registered definition to estimate H5.
  - In accordance with methodological governance, no missing breakouts were imputed as zero, no whole-session return fallback was permitted, and zero synthetic values were fabricated. Confirmatory claims are explicitly suppressed.

---

## Secondary Findings (Family B, $M=42$, Benjamini-Hochberg FDR $q^*=0.05$)

Family B evaluated 42 directional sequential transition units ($14 \text{ Datasets} \times 3 \text{ Transitions}$: Asia $\to$ London, London $\to$ NY, NY $\to$ Asia) using $2 \times 2$ sign contingency tables.

- **Empirical Result**: **0 / 42 units statistically significant** after Benjamini-Hochberg FDR correction.
- **Effect Range**: Odds Ratios ranged from $0.787$ (XAUUSD NY $\to$ Asia) to $1.118$ (USDJPY London $\to$ NY).
- **Lowest Raw $p$-value**: $p = 0.008033$ (XAUUSD NY $\to$ Asia); BH-adjusted $p = 0.0675 > 0.05$.
- **Conclusion**:
  > *"The empirical data fail to reject the null hypothesis of directional independence across session transitions under FDR control ($q^*=0.05$). We find no statistically significant evidence of first-order directional transition predictability across session boundaries in the evaluated corpus. This result does not establish an efficient-market hypothesis, random-walk process, or absence of nonlinear/higher-order dependence."*

---

## Exploratory Findings (Family C)

- **Classification**: Strictly descriptive, exploratory, and non-confirmatory.
- **Forward Horizons**: Multi-horizon evaluation across 1-hour and 4-hour forward windows.
- **Usage**: Characterizes post-breakout drift distributions without inferential multiplicity claims.

---

## Robustness Framework (Discrete 4-Gate Matrix)

```
======================================================================================================
Hypothesis | Gate 1 (Symbol) | Gate 2 (Timeframe) | Gate 3 (Temporal) | Gate 4 (Volatility) | Verdict
======================================================================================================
H1 (Vol)   | NOT_EVALUABLE   | NOT_EVALUABLE      | PASS (85.7%)      | PASS (100.0%)       | MODERATE
H2 (SDER)  | NOT_EVALUABLE   | NOT_EVALUABLE      | FAIL (0.0%)       | FAIL (21.4%)        | NO EVIDENCE
H3 (Rev)   | NOT_EVALUABLE   | NOT_EVALUABLE      | FAIL (0.0%)       | FAIL (64.3%)        | NO EVIDENCE
H4 (Break) | NOT_EVALUABLE   | NOT_EVALUABLE      | FAIL (0.0%)       | FAIL (14.3%)        | NO EVIDENCE
H5 (PBER)  | NOT_EVALUABLE   | NOT_EVALUABLE      | FAIL (64.3%)      | PASS (100.0%)       | NO EVIDENCE
======================================================================================================
```

- Gates 1 and 2 returned `NOT_EVALUABLE` for H1–H4 because omnibus test statistics ($\chi^2_F, Q, \text{McNemar}$) do not yield signed scalar directional effects.
- `NOT_EVALUABLE` gates were strictly preserved and never converted to `PASS` or `FAIL`.

---

## Scientific Limitations

1. **Non-Directional Omnibus Metrics**: H1–H4 rely on non-parametric omnibus tests. Without a signed, directional effect metric, cross-symbol generalization (Gate 1) and cross-timeframe scale stability (Gate 2) cannot be evaluated.
2. **Timeframe & Asset Asymmetry**: Gold historical data cover ~10 years (2016–2026), while Forex data cover ~2.3 years (2024–2026). Cross-asset comparisons must account for differing macro volatility regimes.
3. **H5 Data Resolution**: Evaluating the strict 2-hour post-breakout window requires granular intraday bar sequences. On session aggregate structures without intra-session bar arrays, H5 yields `INSUFFICIENT_DATA`.
4. **Family B Scope Constraint**: Family B tests only first-order linear sign transitions in $2 \times 2$ contingency tables. It does not test nonlinear interactions, volatility conditioning, or magnitude dependencies.
5. **Observational Nature**: All findings reflect historical observational data from MT5 feeds and are subject to market regime evolution.

---

## What R001 Does NOT Establish

To maintain institutional scientific rigor, the R001 study explicitly states that its empirical findings do **NOT** establish:
- **No Trading Strategy**: Statistical differences in volatility or breakout frequencies do not constitute an execution strategy.
- **No Profitability**: Zero economic returns, spreads, commissions, or slippage were modeled.
- **No Predictive Signal**: Ex-post session properties cannot be used as causal directional signals.
- **No Arbitrage**: No market inefficiency or arbitrage opportunity is proven.
- **No Causal Mechanism**: Results describe observational empirical structure, not macroeconomic causality.
- **No EMH Proof**: Failure to reject directional transition dependence does not prove the Efficient Market Hypothesis.
- **No Random-Walk Proof**: Price processes are not proven to follow an ideal Brownian motion.
- **No Live-Trading Validation**: Offline back-testing and statistical evaluation are not equivalent to production execution.

---

## Document Provenance & Final Status

- **Audit Report Reference**: [`docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md`](file:///D:/Athena/docs/research/R001_FINAL_SCIENTIFIC_AUDIT.md)
- **Machine-Readable Empirical Data**: [`artifacts/r001_empirical_mode_b_results.json`](file:///D:/Athena/artifacts/r001_empirical_mode_b_results.json)
- **Milestone Tag**: `r001-empirical-complete`
- **R001 Research Program Status**: **CLOSED & ARCHIVED**.
