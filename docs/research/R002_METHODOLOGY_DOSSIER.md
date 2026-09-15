# ATHENA RESEARCH PROGRAM R002 — METHODOLOGY DOSSIER
## INTRADAY SESSION VOLATILITY HIERARCHY, DIRECTIONAL PAIRWISE CONTRASTS, AND SCALE INVARIANCE

- **Program ID**: `R002`
- **Program Title**: Intraday Session Volatility Hierarchy, Directional Pairwise Contrasts, and Scale Invariance Across Asset Classes
- **Lineage**: Follow-up to `R001_MARKET_SESSION_STRUCTURE`
- **Status**: `RATIFIED BY HUMAN — METHODOLOGY LOCKED`
- **Target Repository**: `D:\Athena`
- **Baseline Git Commit**: `36de4beb0acb3b01964544dbceab31837861e159` (Release Tag: `r001-empirical-complete`)
- **Document Version**: `2.0.0-RATIFIED`
- **Classification**: CONFIDENTIAL RESEARCH SPECIFICATION — NO TRADING IMPLEMENTATION

---

## 0. PRE-RATIFICATION FORENSIC AUDIT & GOVERNANCE CLOSURE

This section records the final governance closure audit conducted to ensure that all methodology definitions are ready for human ratification without unstated assumptions or arbitrary thresholds.

### 0.1 Governance Inconsistencies & Ambiguities Resolved
1. **Sample Size Floor ($N_r$) Governance**:
   - Explicitly clarified that $N_r \ge 100$ is an **OPERATIONAL VALIDITY FLOOR**, not a mathematical requirement of the Wilcoxon signed-rank test.
   - Documented the mathematical baseline: The asymptotic normal approximation with continuity and tie correction requires $N_r \ge 20$, while exact permutation tests are mathematically defined for $N_r \ge 1$.
   - The operational floor of $N_r \ge 100$ was designed to ensure robust statistical power and guard against asymptotic instability in heavy-tailed financial returns (ratified in `D-R002-12`). If $N_r < 100$, the unit is classified as `INSUFFICIENT_DATA` / `NOT_EVALUABLE`. No $p$-values are fabricated.
2. **Session Completeness Threshold Provenance (D-R002-14)**:
   - Audited the origin of the rule: *"A day missing $\ge 20\%$ of expected bars in any session results in the entire trading day block being dropped."*
   - Confirmed that R001 domain models (`SessionObservation` and `TradingDayBlock`) tracked `coverage_ratio` but only required `has_all_sessions` (i.e., observed bar count $> 0$ in all 3 sessions) without a percentage cutoff.
   - Because the 20% missing / 80% coverage cutoff is a newly introduced operational filter, it is **not silently embedded**. It was formally codified as **`D-R002-14 — Trading-Day Session Completeness Rule`** and formally RATIFIED by the human reviewer.
3. **Intentional Strictness of Robustness Gate 1**:
   - Formally confirmed that Gate 1 is intentionally designed as a **STRICT GENERALIZATION GATE**.
   - Requires that directional dominance is concordant across **100% of evaluable confirmatory native timeframes within all 4 symbols** ($S = 4$). It does not use a majority rule or lower threshold. If any symbol is `NOT_EVALUABLE`, Gate 1 becomes `NOT_EVALUABLE (INCOMPLETE_SYMBOL_COVERAGE)`.
4. **Per-Symbol Denominator Governance for Gate 2**:
   - Confirmed that the denominator of Gate 2 is strictly the number of available and evaluable confirmatory native timeframes **for that specific symbol** ($K_s \in \{2, 3, 4\}$). Universal denominators and synthetic timeframes are prohibited.
   - Documented that the ratified $\ge 80\%$ threshold (`D-R002-11`) mathematically requires **100% concordance** across EURUSD ($2/2$), GBPUSD ($3/3$), USDJPY ($2/2$), and XAUUSD ($4/4$).
5. **Bootstrap Degenerate-Variance Protocol**:
   - Specified exact fail-closed behavior: If BCa acceleration/jackknife estimation is degenerate or non-finite, the primary BCa CI is recorded as `DEGENERATE` / `NOT_AVAILABLE`.
   - Percentile bootstrap is computed **strictly as an auxiliary diagnostic**; it is **never silently substituted into confirmatory gates**.
6. **Epistemological Precision in Hierarchy Interpretation**:
   - Eliminated any implication of mathematical equality ($L = NY$). Formally phrased Pattern 3 as: *"no statistically significant directional contrast detected between London and New York"* ($p_{\text{adj}} \ge 0.01$ or 95% CI encompasses zero). Explicitly noted: *failure to reject $H0_3$ does not constitute proof of equality*.
7. **4H Secondary Family Isolation**:
   - Confirmed that the 3 4H datasets ($3 \times 3 = 9$ secondary contrasts) do not enter the primary Holm family ($M=33$), do not affect Holm adjustments, cannot modify confirmatory conclusions, and cannot be post-hoc promoted to confirmatory findings.

---

## 1. PROGRAM CONTEXT & LINEAGE

ATHENA Research Program R001 (*Market Session Structure: Volatility, Volume, and Spread Distributions Across Intraday Windows*) successfully established empirical evidence of non-identical volatility distributions across Asian, London, and New York market sessions. Under rigorous confirmatory testing across 14 institutional-grade intraday datasets spanning two macro asset classes (FX and Precious Metals), R001 demonstrated that intraday market activity is not uniformly or identically distributed across the 24-hour trading cycle.

However, R001 was engineered primarily as an omnibus detection program. Its primary volatility hypothesis ($H1$) utilized a non-parametric omnibus test (the Friedman test) evaluated across the triplet of sessions. While $H1$ rejected the null hypothesis of equal session rank distributions with extreme statistical significance ($p_{\text{adj}} < 10^{-7}$ across all 14 datasets), the omnibus nature of the test yielded two fundamental scientific limitations:

1. **Directional Ambiguity**: The omnibus Friedman test established that at least one session differs from the others, but cannot formally isolate the direction, pairwise ordering, or magnitude of contrasts between specific session pairs (e.g., London vs. Asian, New York vs. Asian, London vs. New York).
2. **Robustness Evaluation Blocker**: Because the omnibus Friedman statistic $\chi^2_F$ is strictly non-directional, Robustness Gate 1 (Symbol Generalization Concordance) and Robustness Gate 2 (Timeframe Scaling Stability) were technically classified as `NOT_EVALUABLE` in R001. A non-directional omnibus metric cannot confirm whether EURUSD, GBPUSD, USDJPY, and XAUUSD share an identical directional hierarchy, or whether higher-frequency representations preserve the same structural ranking.

ATHENA Program R002 is therefore commissioned to resolve these exact scientific frontiers. R002 transitions from omnibus detection to directional, pairwise decomposition and invariance modeling. It investigates whether global financial markets exhibit an invariant, asymmetric pairwise volatility hierarchy, quantifies the exact standardized effect sizes, and subjects this structure to a fully evaluable 4-gate robustness evaluation.

---

## 2. R001 EMPIRICAL EVIDENCE CARRIED FORWARD

To maintain scientific integrity, R002 strictly distinguishes between **established empirical facts**, **exploratory observations**, and **untested hypotheses**:

```
+-----------------------------------------------------------------------------+
|                          EVIDENCE STRATIFICATION                            |
+-----------------------------------------------------------------------------+
| CLASS A: R001-ESTABLISHED EMPIRICAL FACTS                                   |
| - Intraday session volatility distributions are heterogeneous (Friedman      |
|   chi^2_F p_adj < 10^-7 across 14/14 datasets).                             |
| - Volatility rank concordance varies by asset class: Metals exhibit strong  |
|   concordance (Kendall's W ~ 0.35-0.44); FX exhibits moderate concordance    |
|   (Kendall's W ~ 0.12-0.25).                                                |
| - Robustness Gates 1 and 2 were NOT_EVALUABLE under omnibus testing.        |
+-----------------------------------------------------------------------------+
| CLASS B: R001 EXPLORATORY OBSERVATIONS (DESCRIPTIVE ONLY)                   |
| - Median London/Asian NSR ratios observed between 1.35 and 1.85.            |
| - Median NY/Asian NSR ratios observed between 1.20 and 1.70.                |
| - Median London/NY NSR ratios observed near parity (0.95 to 1.10).          |
| - These ratios were descriptive medians and DO NOT constitute confirmatory   |
|   proof of a universal directional hierarchy.                               |
+-----------------------------------------------------------------------------+
| CLASS C: R002 PRE-SPECIFIED HYPOTHESES (TO BE CONFIRMATORILY TESTED)        |
| - Whether London systematically exceeds Asian realized volatility (H1_1).   |
| - Whether New York systematically exceeds Asian realized volatility (H1_2).  |
| - Whether London and New York exhibit differential volatility (H1_3).       |
| - Whether pairwise directionality is invariant across symbols and scales.   |
+-----------------------------------------------------------------------------+
```

---

## 3. CANDIDATE RESEARCH QUESTIONS

Three candidate research questions were formulated and evaluated for ATHENA R002:

### Candidate Question 1: Pre-Specified Directional Pairwise Hierarchy & Scale Invariance [RECOMMENDED]
> *"Across liquid foreign exchange and precious metals markets, does realized intraday session volatility follow a stable pairwise directional hierarchy where London and New York sessions systematically exceed the Asian session ($\sigma_{\text{London}} > \sigma_{\text{Asian}}$, $\sigma_{\text{NY}} > \sigma_{\text{Asian}}$), and what is the empirical direction and magnitude of the contrast between London and New York ($\sigma_{\text{London}}$ vs. $\sigma_{\text{NY}}$) across symbols, native timeframes, and volatility regimes?"*

- **Pros**:
  - Explicitly frames directional contrasts as hypotheses to be tested, without assuming the conclusion.
  - Enables direct post-hoc decomposition of R001 omnibus findings.
  - Transforms Robustness Gates 1 and 2 into fully evaluable signed metrics ($r_{\text{rb}}$).
  - Uses the 14 verified Parquet datasets without requiring external data acquisition.
- **Cons**: Requires formal multiplicity control ($M = 33$ or $M = 42$) to govern contrasts.
- **Scientific Classification**: Pre-specified Confirmatory Pairwise Investigation.

### Candidate Question 2: Neutral Non-Directional Pairwise Decomposition
> *"Across liquid foreign exchange and precious metals markets, what are the pairwise realized volatility differentials between intraday sessions ($\Delta_{L-A}, \Delta_{NY-A}, \Delta_{L-NY}$), and do these differentials significantly deviate from zero across symbols and timeframes under two-sided non-directional testing?"*

- **Pros**: Zero directional assumptions; completely neutral priors.
- **Cons**: Forfeits statistical power if one-sided directional hypotheses are theoretically warranted; does not explicitly test the specific market structure hypothesis of Western session dominance.
- **Scientific Classification**: Neutral Confirmatory Difference Testing.

### Candidate Question 3: Cross-Asset Regime Transmission & Boundary Sensitivity
> *"Does the session volatility ratio exhibit systemic co-movement across assets during macro stress regimes, and how sensitive are session volatility estimates to boundary perturbations of $\pm 15$ to $\pm 60$ minutes?"*

- **Pros**: Investigates structural boundary artifacts and macro stress dynamics.
- **Cons**: High data attrition due to multi-asset calendar alignment (reduces XAUUSD 10-year sample to the 2.3-year FX overlap); boundary shifts are secondary sensitivity checks rather than primary phenomena.
- **Scientific Classification**: Exploratory / Sensitivity Research.

---

## 4. RECOMMENDED RESEARCH QUESTION

**Candidate Question 1 is recommended as the core mission of ATHENA R002, with the explicit caveat that the hierarchy is a PRE-SPECIFIED HYPOTHESIS, NOT AN ASSUMED FACT.**

```
RECOMMENDED R002 PRIMARY RESEARCH QUESTION:
"Across liquid foreign exchange and precious metals markets, does realized intraday session
volatility follow a stable pairwise directional hierarchy where London and New York sessions
systematically exceed the Asian session (sigma_London > sigma_Asian, sigma_NY > sigma_Asian),
and what is the empirical direction and magnitude of the contrast between London and
New York (sigma_London vs. sigma_NY) across symbols, native timeframes, and volatility regimes?"
```

### Justification:
1. **Resolves R001 Lineage**: Directly answers the core scientific question raised by R001's omnibus rejection.
2. **Honest Epistemology**: Treats Western session dominance as an empirical hypothesis to be falsified, not an established axiom.
3. **Enables Robustness Evaluation**: Provides signed directional effect sizes necessary to evaluate Gate 1 (Symbol Generalization) and Gate 2 (Timeframe Stability).
4. **Independent Interpretability**: Each of the three contrasts is tested independently. Support for one contrast (e.g., $L > A$) does not require support for all contrasts.

---

## 5. CONFIRMATORY HYPOTHESES

For each confirmatory dataset $k$, R002 evaluates three matched within-day pairwise contrasts:

### Pairwise Contrast 1: London vs. Asian (Primary Dominance)
- **Null Hypothesis ($H0_1$)**: The distribution of paired differences $\Delta_{L-A, i} = \text{NSR}_{\text{London}, i} - \text{NSR}_{\text{Asian}, i}$ has non-positive median:
  $$H0_1: \text{Median}(\Delta_{L-A}) \le 0$$
- **Alternative Hypothesis ($H1_1$)**: London session volatility systematically exceeds Asian session volatility:
  $$H1_1: \text{Median}(\Delta_{L-A}) > 0$$

### Pairwise Contrast 2: New York vs. Asian (Secondary Dominance)
- **Null Hypothesis ($H0_2$)**: The distribution of paired differences $\Delta_{NY-A, i} = \text{NSR}_{\text{NY}, i} - \text{NSR}_{\text{Asian}, i}$ has non-positive median:
  $$H0_2: \text{Median}(\Delta_{NY-A}) \le 0$$
- **Alternative Hypothesis ($H1_2$)**: New York session volatility systematically exceeds Asian session volatility:
  $$H1_2: \text{Median}(\Delta_{NY-A}) > 0$$

### Pairwise Contrast 3: London vs. New York (Western Peak Contrast)
- **Null Hypothesis ($H0_3$)**: The distribution of paired differences $\Delta_{L-NY, i} = \text{NSR}_{\text{London}, i} - \text{NSR}_{\text{NY}, i}$ has median equal to zero:
  $$H0_3: \text{Median}(\Delta_{L-NY}) = 0$$
- **Alternative Hypothesis ($H1_3$)**: London and New York session volatilities differ in median:
  $$H1_3: \text{Median}(\Delta_{L-NY}) \ne 0$$

*Governance Note on Directionality*: Contrasts 1 and 2 are directional (one-sided) based on strong theoretical priors regarding global liquidity distribution. Contrast 3 is two-sided (non-directional) because European vs. American discovery dominance varies by asset. (Formally ratified in `D-R002-03`).

---

## 6. SECONDARY HYPOTHESES

Secondary analyses carry formal testing protocols but are distinct from the primary confirmatory family:

### Secondary Hypothesis 1: Cross-Asset Directional Concordance ($H_{\text{SYM}}$)
- **Objective**: Test whether the sign of $r_{\text{rb}}(\Delta_{L-A})$ and $r_{\text{rb}}(\Delta_{NY-A})$ is identical across all four tested symbols.
- **Hypothesis**: $H1_{\text{SYM}}: \text{sgn}(r_{\text{rb}, s}) = +1 \; \forall s \in \{\text{XAUUSD}, \text{EURUSD}, \text{GBPUSD}, \text{USDJPY}\}$.

### Secondary Hypothesis 2: Timeframe Scale Invariance ($H_{\text{TF}}$)
- **Objective**: Test whether the standardized effect size $r_{\text{rb}}$ decays monotonically as bar sampling frequency coarsens.
- **Hypothesis**: $H1_{\text{TF}}$: Rank correlation between sampling frequency (minutes per bar) and $r_{\text{rb}}$ is non-negative (effect does not vanish at lower sampling frequencies).

### Secondary Evaluation: 4H Dataset Behavior
- The 3 4H datasets ($3 \times 3 = 9$ tests) are analyzed as an independent secondary family to quantify the boundary limits of bar aggregation. They **do not enter the primary Holm family ($M=33$)** and cannot alter confirmatory findings.

---

## 7. EXPLORATORY ANALYSES

The following analyses are descriptive and generate zero confirmatory inference claims:

1. **Alternative Volatility Estimators**:
   - Log-Range: $\text{LR}_{s, i} = \ln(\text{High}_{s, i} / \text{Low}_{s, i})$.
   - ATR-Normalized Range: $\text{ANR}_{s, i} = (\text{High}_{s, i} - \text{Low}_{s, i}) / \text{ATR}_{14, i-1}$.
   - Parkinson Extreme Value Volatility across intra-session sub-bars.
2. **Boundary Window Perturbations**:
   - Shifting session boundaries by $\pm 15, \pm 30, \pm 60$ minutes to evaluate timezone sensitivity and opening-spike artifacts.
3. **Session Overlap Dynamics**:
   - Isolating the 12:00–16:00 UTC London/New York overlap window as an independent volatility event.
4. **Day-of-Week Modulation**:
   - Testing whether Monday session ratios differ from Friday session ratios (weekend positioning vs. weekend closing flows).

---

## 8. STATISTICAL UNIT & BLOCKING STRUCTURE

### Definition of the Statistical Unit
The fundamental statistical unit of observation is the **Trading Day Block ($D_i$)**.

To eliminate intraday pseudo-replication and autocorrelation across sessions, session ranges are **never** pooled as independent random variables. Each valid trading day $D_i$ yields an indivisible matched observation triplet:
$$\mathbf{y}_i = \left( \text{NSR}_{\text{Asian}, i}, \; \text{NSR}_{\text{London}, i}, \; \text{NSR}_{\text{NY}, i} \right)$$

### Paired Within-Day Differences
Pairwise comparisons are evaluated strictly as paired within-day differences:
$$\Delta_{L-A, i} = \text{NSR}_{\text{London}, i} - \text{NSR}_{\text{Asian}, i}$$
$$\Delta_{NY-A, i} = \text{NSR}_{\text{NY}, i} - \text{NSR}_{\text{Asian}, i}$$
$$\Delta_{L-NY, i} = \text{NSR}_{\text{London}, i} - \text{NSR}_{\text{NY}, i}$$

### Trading Day Inclusion / Exclusion Criteria (Fail-Closed)
A trading day block $D_i$ is included in the test sample if and only if:
1. **Completeness Protocol (`D-R002-14`)**:
   - *Ratified Operational Standard*: All three constituent sessions contain $\ge 80\%$ of expected bars for that timeframe (missing $< 20\%$).
   - *Alternative Standard*: Sessions exist with $\ge 1$ bar ($bars\_count > 0$, strictly inheriting R001 `has_all_sessions`).
2. **Calendar Validity**: Standard trading days (Monday 00:00 UTC through Friday 23:59 UTC). Weekends and exchange holidays are dropped.
3. **Data Sanity**: $\text{Open}_{s, i} > 0$ and $\text{High}_{s, i} \ge \text{Low}_{s, i} > 0$ across all three sessions.
4. **Indivisibility Rule**: If any single session in day $i$ fails completeness or sanity, the **entire trading day block $D_i$ is dropped**. No partial pairs, imputation, zero-filling, or interpolation are permitted.

---

## 9. DATASET ELIGIBILITY & TIMEFRAME MATRIX

Forensic audit of `datasets/dataset_registry.yaml` confirms exactly 14 R001-eligible intraday datasets.

### Complete Intraday Dataset Matrix

| Symbol | 1M | 5M | 15M | 1H | 4H | Total R001 Eligible | Confirmatory (Option A: Exclude 4H) | Secondary (Option A: 4H Only) | Confirmatory (Option B: Include 4H) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **XAUUSD** | Yes (3.49M) | Yes (698K) | Yes (234K) | Yes (58.5K) | Yes (15.3K) | **5** | 4 | 1 | 5 |
| **EURUSD** | Yes (875K) | Yes (175K) | *Corrupt (612)* | *Corrupt (612)* | *Corrupt (612)* | **2** | 2 | 0 | 2 |
| **GBPUSD** | *Missing* | Yes (166K) | Yes (55.5K) | Yes (13.9K) | Yes (3.48K) | **4** | 3 | 1 | 4 |
| **USDJPY** | *Missing* | *Corrupt (58K)*| Yes (58.4K) | Yes (14.6K) | Yes (3.66K) | **3** | 2 | 1 | 3 |
| **TOTALS** | **2** | **3** | **3** | **3** | **3** | **14** | **11** | **3** | **14** |

*Registry Audit Notes*:
- EURUSD 15M, 1H, 4H have only 612 rows (corrupt daily-data copies) with `health_status: CRITICAL`.
- USDJPY 5M has 58,398 rows with `health_status: CRITICAL`.
- 30M datasets **do not exist** in the registry for any symbol.
- There are exactly **three 4H datasets** among the 14 R001 datasets.

### Dataset Counts Summary
- **Total Intraday Registered**: 14 datasets
- **Total R001 Eligible**: 14 datasets
- **Option A (Exclude 4H from Confirmatory)** [RECOMMENDED]:
  - Confirmatory: **11 datasets**
  - Secondary (4H): **3 datasets**
  - Confirmatory Multiplicity: $M = 11 \times 3 = \mathbf{33}$ tests
- **Option B (Include 4H in Confirmatory)**:
  - Confirmatory: **14 datasets**
  - Secondary (4H): **0 datasets**
  - Confirmatory Multiplicity: $M = 14 \times 3 = \mathbf{42}$ tests

---

## 10. ANALYTICAL SESSION DEFINITIONS

R002 freezes the canonical 8-hour UTC session partition established in R001:

- **Asian Session**: `00:00:00` UTC to `07:59:59.999` UTC
- **London Session**: `08:00:00` UTC to `15:59:59.999` UTC
- **New York Session**: `16:00:00` UTC to `23:59:59.999` UTC

### Boundary Mechanics
- Exact half-open intervals: $[t_{\text{start}}, t_{\text{end}})$.
- A bar is assigned to session $S$ based on its open timestamp: $t_{\text{open}} \in [t_{\text{start}}, t_{\text{end}})$.
- Zero modification to canonical boundaries is permitted in confirmatory testing.

---

## 11. VOLATILITY METRIC FORMULATIONS

### Primary Metric: Normalized Session Range (NSR)
Realized session volatility is measured by Normalized Session Range:
$$\text{NSR}_{s, i} = \frac{\text{High}_{s, i} - \text{Low}_{s, i}}{\text{Open}_{s, i}}$$
where:
- $\text{High}_{s, i} = \max_{t \in \text{Session } s, i} \{ \text{High}_{t} \}$
- $\text{Low}_{s, i} = \min_{t \in \text{Session } s, i} \{ \text{Low}_{t} \}$
- $\text{Open}_{s, i}$ is the opening price of the first bar in session $s$ on day $i$.

**Properties**: Scale-free, non-negative, preserves extreme intraday range without requiring tick-level data.

---

## 12. STATISTICAL TEST MACHINERY: WILCOXON SIGNED-RANK

Because daily session volatility differences $\Delta_i$ exhibit heavy tails, skewness, and non-normality, paired $t$-tests are scientifically invalid. R002 mandates the **Paired Wilcoxon Signed-Rank Test**.

### Mathematical Specification
For a paired difference vector $\mathbf{\Delta} = \{\Delta_1, \Delta_2, \dots, \Delta_N\}$:

1. **Zero Differences**:
   - *Primary Rule (Standard Wilcoxon)*: Drop exact zero differences ($\Delta_i = 0$). Let $N_r$ be the number of non-zero differences:
     $$N_r = \sum_{i=1}^N \mathbb{I}_{\{\Delta_i \ne 0\}}$$
   - *Sensitivity Rule (Pratt's Method)*: Included in exploratory sensitivity analysis (`D-R002-12`).
2. **Absolute Ranking & Ties**:
   - Rank absolute differences $|\Delta_i|$ from 1 to $N_r$.
   - If tied absolute differences exist ($|\Delta_i| = |\Delta_j|$), assign the **average (mid) rank** to all tied observations.
3. **Rank Sums**:
   $$W^+ = \sum_{i=1, \Delta_i > 0}^{N_r} R_i, \quad W^- = \sum_{i=1, \Delta_i < 0}^{N_r} R_i$$
   Note that $W^+ + W^- = \frac{N_r(N_r + 1)}{2}$.
4. **Test Statistic & Asymptotic $z$-Score**:
   For $N_r > 50$, compute the continuity-corrected $z$-statistic:
   $$z = \frac{W^+ - \frac{N_r(N_r + 1)}{4} - 0.5 \cdot \text{sgn}\left(W^+ - \frac{N_r(N_r + 1)}{4}\right)}{\sigma_W}$$
   where $\sigma_W$ includes the exact tie correction:
   $$\sigma_W = \sqrt{\frac{N_r(N_r + 1)(2N_r + 1) - \frac{1}{2} \sum_{j=1}^g t_j (t_j^2 - 1)}{24}}$$
   where $g$ is the number of tied groups and $t_j$ is the size of tied group $j$.
5. **Sample Size Floor Policy (`D-R002-12`)**:
   - *Mathematical Requirement*: $N_r \ge 20$ for valid asymptotic normal approximation with continuity correction; $N_r \ge 1$ for exact permutation calculation.
   - *Ratified Operational Validity Floor*: $N_r \ge 100$ valid trading days. If $N_r < 100$, the unit is marked `INSUFFICIENT_DATA` / `NOT_EVALUABLE`. No $p$-values are fabricated. (Formally ratified in `D-R002-12`).

---

## 13. EFFECT SIZE ESTIMATORS & CONFIDENCE INTERVALS

### 1. Standardized Effect Size: Rank-Biserial Correlation ($r_{\text{rb}}$)
The primary non-parametric standardized effect size is the rank-biserial correlation:
$$r_{\text{rb}} = \frac{W^+ - W^-}{W^+ + W^-} = \frac{W^+ - W^-}{\frac{N_r(N_r + 1)}{2}}$$

**Unambiguous Sign Convention**:
- For contrast $\Delta(A, B) = \text{NSR}_A - \text{NSR}_B$:
  - $r_{\text{rb}} > 0 \iff$ Session $A$ systematically dominates Session $B$.
  - $r_{\text{rb}} = +1.0 \iff \text{NSR}_{A, i} > \text{NSR}_{B, i}$ on 100% of non-tied days.
  - $r_{\text{rb}} = -1.0 \iff \text{NSR}_{B, i} > \text{NSR}_{A, i}$ on 100% of non-tied days.
  - $r_{\text{rb}} = 0.0 \iff$ exact rank symmetry between sessions.
- Applied to R002 contrasts:
  - $\Delta_{L-A}$: $r_{\text{rb}} > 0 \implies$ London > Asian.
  - $\Delta_{NY-A}$: $r_{\text{rb}} > 0 \implies$ New York > Asian.
  - $\Delta_{L-NY}$: $r_{\text{rb}} > 0 \implies$ London > New York; $r_{\text{rb}} < 0 \implies$ New York > London.

### 2. Dual Descriptive Reporting
In addition to $r_{\text{rb}}$, every test reports:
- **Median Paired Difference**: $\text{Median}(\Delta) = \text{median}(\text{NSR}_A - \text{NSR}_B)$
- **Median Session Ratio**: $\text{Median Ratio} = \text{median}(\text{NSR}_A / \text{NSR}_B)$ (for days where $\text{NSR}_B > 0$).

---

## 14. MULTIPLE TESTING GOVERNANCE

To prevent false discovery rate inflation across multiple datasets and contrasts, R002 defines a unified confirmatory family governed by **Holm-Bonferroni FWER Step-Down**:

- **Target Family**: All primary pairwise contrasts across all confirmatory datasets.
- **Family Multiplicity ($M$)**:
  - Under Option A (Exclude 4H): $M = 11 \times 3 = \mathbf{33}$ tests.
  - Under Option B (Include 4H): $M = 14 \times 3 = \mathbf{42}$ tests.
- **Family-Wise Error Rate**: FWER $\alpha = 0.01$ (Institutional conservative gate).
- **Algorithm**:
  1. Rank raw $p$-values across all $M$ tests: $p_{(1)} \le p_{(2)} \le \dots \le p_{(M)}$.
  2. Adjusted significance threshold for rank $i$: $\alpha_{(i)} = \frac{\alpha}{M - i + 1}$.
  3. Reject $H0_{(i)}$ if $p_{(j)} \le \alpha_{(j)}$ for all $j \le i$.
  4. Adjusted $p$-values: $p_{\text{adj},(i)} = \min\left(1, \max_{j \le i} \{ (M - j + 1) p_{(j)} \} \right)$.

*Governance Clarification on p-Values*: Exactly ONE primary $p$-value is generated per dataset $\times$ contrast unit. Descriptive effect sizes ($r_{\text{rb}}$, median difference), bootstrap confidence intervals, robustness gate calculations, and secondary/exploratory analyses do **NOT** enter or inflate the primary Holm family.

---

## 15. BLOCK-PRESERVING RESAMPLING METHOD

Financial markets exhibit multi-day volatility clustering (ARCH effects). Naive i.i.d. bootstrap artificially narrows confidence intervals and inflates precision.

### Resampling Architecture
1. **Resampling Unit**: Contiguous blocks of **Trading Days ($D_i$)**.
2. **Matched Triplet Preservation**: The bootstrap resamples the daily block index $i$. All three sessions within day $i$ are drawn together using the identical bootstrap draw:
   $$\mathbf{y}_i^* = \left( \text{NSR}_{\text{Asian}, i}^*, \; \text{NSR}_{\text{London}, i}^*, \; \text{NSR}_{\text{NY}, i}^* \right)$$
   This guarantees that within-day cross-session covariance is 100% preserved. The sessions are **never** resampled independently.
3. **Stationary Block Bootstrap**:
   - Block length $L$ follows a geometric distribution with mean $\mathbb{E}[L] = 5$ trading days (1 calendar trading week).
   - Number of bootstrap iterations: $B = 2,000$.
4. **BCa Confidence Intervals & Degeneracy Protocol**:
   - 95% Bias-Corrected and Accelerated (BCa) bootstrap confidence intervals for $r_{\text{rb}}$ and $\text{Median}(\Delta)$.
   - Acceleration parameter $a$ computed via jackknife across daily blocks.
   - **Degenerate Variance Rule**: If the jackknife acceleration parameter $a$ is undefined, zero variance occurs, or BCa fails to converge:
     - The BCa CI is explicitly recorded as `DEGENERATE` / `NOT_AVAILABLE`.
     - The primary point estimate ($r_{\text{rb}}$) is preserved.
     - Percentile bootstrap is computed **strictly as an auxiliary diagnostic**.
     - Percentile CI **must NEVER be silently substituted into a confirmatory gate**.

---

## 16. HIERARCHY ACCEPTANCE & INTERPRETATION PROTOCOLS

To prevent conflation between statistical testing and qualitative interpretation, R002 strictly distinguishes **Statistical Evidence** from **Hierarchy Interpretation**:

```
+-----------------------------------------------------------------------------+
|                STATISTICAL EVIDENCE VS HIERARCHY INTERPRETATION             |
+-----------------------------------------------------------------------------+
| STATISTICAL EVIDENCE (Objective, Mathematical):                            |
| Each pairwise contrast is evaluated independently:                          |
| - Contrast 1 (L - A): p_adj < 0.01, r_rb > 0                                 |
| - Contrast 2 (NY - A): p_adj < 0.01, r_rb > 0                                |
| - Contrast 3 (L - NY): p_adj < 0.01, r_rb != 0                               |
| Each contrast stands on its own merit regardless of composite status.        |
+-----------------------------------------------------------------------------+
| HIERARCHY INTERPRETATION (Descriptive Classification):                      |
| Evaluates the collective pattern across the three contrasts for dataset k:  |
| 1. Pattern 1 (London-Dominant Western Hierarchy):                           |
|    L > A (sig) AND NY > A (sig) AND L > NY (sig, r_rb > 0)                  |
| 2. Pattern 2 (New York-Dominant Western Hierarchy):                         |
|    L > A (sig) AND NY > A (sig) AND NY > L (sig, r_rb < 0)                  |
| 3. Pattern 3 (Dual Peak Parity over Asia) [RECOMMENDED INTERPRETATION]:     |
|    L > A (sig) AND NY > A (sig) AND no statistically significant            |
|    directional contrast detected between London and New York                |
|    (p_adj >= 0.01 or 95% CI encompasses zero).                              |
|    NOTE: Failure to reject L-NY does NOT constitute proof of equality.       |
| 4. Pattern 4 (Single Session Dominance):                                    |
|    Only ONE of L > A or NY > A is statistically significant                 |
| 5. Pattern 5 (No Hierarchy / Uniformity):                                   |
|    Neither L > A nor NY > A is statistically significant                    |
+-----------------------------------------------------------------------------+
```

*Scientific Rationale for Pattern 3*: Market-microstructure theory indicates that European vs. American volume leadership depends on the currency pair (European currencies vs. JPY/Metals). Formalizing Pattern 3 ensures that parity between London and New York does not falsely invalidate the core finding that Western sessions dominate Asian liquidity. (Subject to `D-R002-09`).

---

## 17. DISCRETE 4-GATE ROBUSTNESS FRAMEWORK

R002 evaluates a discrete 4-gate robustness framework using standardized rank-biserial correlations ($r_{\text{rb}}$) and non-parametric hypothesis tests with strict denominator and sample floor governance. Robustness gates are secondary inferential filters designed to challenge the confirmatory findings across cross-asset generalization, temporal stationarity, scale invariance, and macro volatility stress.

### Gate 1: Cross-Asset Symbol Generalization Concordance (`D-R002-10`)
- **Scientific Purpose**: Evaluates cross-asset generalizability to verify that directional session volatility heterogeneity is an intrinsic structural property of global macro markets, rather than an asset-specific idiosyncrasy confined to precious metals or specific currency pairs.
- **Mathematical Criterion**: For each registered asset symbol $s \in \{\text{XAUUSD}, \text{EURUSD}, \text{GBPUSD}, \text{USDJPY}\}$, symbol concordance requires that 100% of its evaluable confirmatory native timeframes exhibit positive rank-biserial correlation and statistical significance under unified Holm-Bonferroni FWER control:
  $$\forall k \in K_s: \quad r_{\text{rb}, s, k} > 0 \quad \text{AND} \quad p_{\text{adj}, s, k} < \alpha \quad (\alpha = 0.01)$$
  The primary evaluation focuses on the pre-specified directional contrasts $L > A$ and $NY > A$.
- **Sample / Evaluability Floor**: Requires all $S = 4$ registered symbols to be fully evaluable ($S_{\text{eval}} = 4$). Each symbol must contain $\ge 1$ evaluable confirmatory timeframe meeting the operational validity floor ($N_r \ge 100$ valid daily blocks).
- **PASS Condition**: Passed if and only if $S_{\text{concordant}} / S_{\text{eval}} = 4/4$ (100% concordance across all four symbols).
- **FAIL Condition**: Failed if $S_{\text{eval}} = 4$ but one or more symbols fail concordance ($S_{\text{concordant}} < 4$).
- **NOT_EVALUABLE Condition**: Marked `NOT_EVALUABLE (INCOMPLETE_COVERAGE)` if any registered symbol has zero evaluable timeframes (e.g. data corruption, missing files, or $N_r < 100$). Gate 1 fail-closed policy strictly prohibits defaulting to PASS or FAIL when symbol coverage is incomplete.

### Gate 2: Timeframe Stability & Scale Invariance (`D-R002-11`)
- **Scientific Purpose**: Evaluates scale invariance across temporal aggregation resolutions (M1 to H1) to ensure the observed session range differentials reflect genuine macro session volume and volatility dynamics rather than discrete bar sampling granularity artifacts.
- **Mathematical Criterion**: Evaluated on strictly per-symbol native denominators ($K_s \in \{2, 3, 4\}$). For each symbol $s$, stability requires:
  $$\frac{K_{s, \text{concordant}}}{K_{s, \text{eval}}} \ge 0.80 \quad \text{where concordant timeframe requires } r_{\text{rb}, s, k} > 0 \text{ and } p_{\text{adj}, s, k} < \alpha$$
  Given the native timeframe counts in the registry, the mathematical reality of the $\ge 80\%$ threshold enforces:
  - XAUUSD ($K_{\text{XAU}} = 4$): requires $4/4$ (100%, since $3/4 = 75\% < 80\%$)
  - EURUSD ($K_{\text{EUR}} = 2$): requires $2/2$ (100%, since $1/2 = 50\% < 80\%$)
  - GBPUSD ($K_{\text{GBP}} = 3$): requires $3/3$ (100%, since $2/3 = 66.7\% < 80\%$)
  - USDJPY ($K_{\text{JPY}} = 2$): requires $2/2$ (100%, since $1/2 = 50\% < 80\%$)
  Thus, Gate 2 requires 100% concordance across all 11 confirmatory datasets without allowing a single dissenting native resolution. Universal pooled denominators are strictly prohibited.
- **Sample / Evaluability Floor**: A symbol requires $K_{s, \text{eval}} \ge 2$ evaluable confirmatory timeframes. Each timeframe must have $N_r \ge 100$ valid daily blocks.
- **PASS Condition**: Passed if all 4 symbols achieve stability ratio $\ge 0.80$.
- **FAIL Condition**: Failed if any evaluable symbol achieves stability ratio $< 0.80$.
- **NOT_EVALUABLE Condition**: Marked `NOT_EVALUABLE` for a symbol if $K_{s, \text{eval}} < 2$, or globally if any symbol cannot be evaluated.

### Gate 3: Temporal Stability & Historical Sub-Period Stationarity (`D-R002-08`, `D-R002-15`)
- **Scientific Purpose**: Tests historical stationarity and structural persistence over market cycles, verifying that the session volatility expansion is durable across distinct multi-year eras and not driven by transient geopolitical, regulatory, or macroeconomic shocks.
- **Mathematical Criterion**: Partitions valid post-filter daily blocks chronologically into two equal eras:
  $$\text{Era 1 (Historical)} = \{D_1, \dots, D_{\lfloor N/2 \rfloor}\}, \quad \text{Era 2 (Contemporary)} = \{D_{\lfloor N/2 \rfloor + 1}, \dots, D_N\}$$
  The primary contrast (London > Asian NSR) is evaluated independently in Era 1 and Era 2 using one-sided Wilcoxon signed-rank tests. Gate 3 PASS requires BOTH eras to satisfy:
  $$r_{\text{rb}, \text{Era 1}} > 0 \quad \text{AND} \quad p_{\text{raw}, \text{Era 1}} < 0.01$$
  $$\text{AND} \quad r_{\text{rb}, \text{Era 2}} > 0 \quad \text{AND} \quad p_{\text{raw}, \text{Era 2}} < 0.01$$
- **Sample / Evaluability Floor**: Minimum-era sample floor of $N_{\text{era}} \ge 50$ valid non-zero paired daily blocks in EACH era ($N_{\text{total}} \ge 100$). P-values and effect sizes must never be fabricated or imputed when $N_{\text{era}} < 50$.
- **PASS Condition**: Passed for a dataset if both Era 1 and Era 2 independently satisfy $r_{\text{rb}} > 0$ and raw $p < 0.01$. Gate 3 aggregates across datasets to PASS if all evaluable confirmatory datasets pass Gate 3.
- **FAIL Condition**: Failed for a dataset if either era exhibits $r_{\text{rb}} \le 0$ or raw $p \ge 0.01$. Gate 3 aggregates across datasets to FAIL if any evaluable confirmatory dataset fails.
- **NOT_EVALUABLE Condition**: Marked `NOT_EVALUABLE` with reason `INSUFFICIENT_ERA_SAMPLE` if either era has $N_{\text{era}} < 50$. Aggregates to `NOT_EVALUABLE` across the study if any confirmatory dataset is unevaluable.

### Gate 4: Macro Volatility Regime Invariance (`D-R002-16`)
- **Scientific Purpose**: Tests invariance to ambient market volatility conditions, demonstrating that session volatility heterogeneity persists during quiet (compression), normal, and stressed (crisis/expansion) market environments.
- **Mathematical Criterion**: Classifies each trading day $i$ using the strictly causal Lag-1 14-day Average True Range computed on daily bars:
  $$\text{ATR}_{14, i-1} = \frac{1}{14} \sum_{k=1}^{14} \text{TR}_{i-k} \quad (\text{zero lookahead})$$
  Valid post-filter daily blocks are partitioned into three empirical terciles based on sample percentiles:
  - Low Volatility Tercile ($T_1$): $\text{ATR}_{14, i-1} \le 33.333\text{rd percentile}$
  - Medium Volatility Tercile ($T_2$): $33.333\text{rd percentile} < \text{ATR}_{14, i-1} \le 66.667\text{th percentile}$
  - High Volatility Tercile ($T_3$): $\text{ATR}_{14, i-1} > 66.667\text{th percentile}$
  The London > Asian contrast is evaluated independently within each tercile. Gate 4 PASS requires:
  $$r_{\text{rb}, T_1} > 0 \quad \text{AND} \quad r_{\text{rb}, T_2} > 0 \quad \text{AND} \quad r_{\text{rb}, T_3} > 0$$
  As secondary robustness, NO independent $p$-value requirement is imposed across terciles; consistency of effect sign ($r_{\text{rb}} > 0$) across all three macro volatility terciles is the ratified standard.
- **Sample / Evaluability Floor**: Each tercile requires an evaluability floor of $N_{\text{tercile}} \ge 30$ valid non-zero paired daily blocks ($N_{\text{total}} \ge 90$).
- **PASS Condition**: Passed for a dataset if $r_{\text{rb}} > 0$ across all three terciles (Low, Mid, High). Aggregates across datasets to PASS if all evaluable confirmatory datasets pass Gate 4.
- **FAIL Condition**: Failed for a dataset if any tercile exhibits $r_{\text{rb}} \le 0$. Aggregates across datasets to FAIL if any evaluable confirmatory dataset fails.
- **NOT_EVALUABLE Condition**: Marked `NOT_EVALUABLE` with reason `INSUFFICIENT_TERCILE_SAMPLE` if any tercile has $N_{\text{tercile}} < 30$. Aggregates to `NOT_EVALUABLE` across the study if any confirmatory dataset is unevaluable.

| Robustness Gate | Target Dimension | Metric / Criterion | Ratified Passing Threshold | Status in R002 |
| :--- | :--- | :--- | :--- | :--- |
| **Gate 1: Symbol Generalization** | Cross-Asset Concordance | Sign of $r_{\text{rb}}$ for $L > A$ and $NY > A$ across symbols | Identical sign in $4/4$ symbols (100%) with $p_{\text{adj}} < 0.01$ | **RATIFIED (`D-R002-10`)** |
| **Gate 2: Timeframe Stability** | Scale Invariance | Preservation of sign across native resolutions | $r_{\text{rb}} > 0$ in $\ge 80\%$ of native TFs per symbol | **RATIFIED (`D-R002-11`)** |
| **Gate 3: Temporal Stability** | Historical Stationarity | 50/50 Chronological Split Concordance | $r_{\text{rb}} > 0$ and $p < 0.01$ in both Era 1 and Era 2 ($N_{\text{era}} \ge 50$) | **RATIFIED (`D-R002-15`)** |
| **Gate 4: Regime Invariance** | Macro Stress Invariance | Stratified across Lag-1 ATR(14) Terciles | $r_{\text{rb}} > 0$ across Low, Mid, High terciles ($N_{\text{tercile}} \ge 30$) | **RATIFIED (`D-R002-16`)** |

---

## 18. TEMPORAL SPLIT ARCHITECTURE

To evaluate Gate 3 (Temporal Stability), each dataset is partitioned chronologically:
1. **Filtering Precedence**: The 50/50 split is executed strictly **after** invalid and incomplete trading days are dropped.
2. **Observation Index Split**:
   - **Era 1 (Historical)**: Trading day blocks $i \in \{1, \dots, \lfloor N/2 \rfloor\}$.
   - **Era 2 (Contemporary)**: Trading day blocks $i \in \{\lfloor N/2 \rfloor + 1, \dots, N\}$.
3. **Sample Adequacy**:
   - XAUUSD: ~2,500 valid days $\implies \sim 1,250$ days per era.
   - FX Pairs (EURUSD, GBPUSD, USDJPY): ~580–610 valid days $\implies \sim 290$–$305$ days per era.
   - All datasets comfortably exceed sample floor requirements in both eras.
4. **Evaluation**: Pairwise Wilcoxon tests are executed independently within each era. Gate 3 passes if directional signs match and both achieve $p < 0.01$. Gate 3 is secondary robustness; it does not generate new confirmatory hypotheses.

---

## 19. VOLATILITY REGIME STRATIFICATION

To evaluate Gate 4 (Regime Invariance), trading days are stratified into three macro volatility regimes:
1. **Regime Metric**: 14-day Average True Range computed at the close of trading day $i-1$:
   $$\text{ATR}_{14, i-1} = \frac{1}{14} \sum_{k=1}^{14} \text{TR}_{i-k}$$
2. **Zero Lookahead Guarantee**: Classification of day $i$ uses strictly prior information.
3. **Partitioning**:
   - **Tercile 1 (Low Volatility)**: Days where $\text{ATR}_{14, i-1} \le 33.3\text{rd percentile}$.
   - **Tercile 2 (Medium Volatility)**: Days where $33.3\text{rd percentile} < \text{ATR}_{14, i-1} \le 66.7\text{th percentile}$.
   - **Tercile 3 (High Volatility)**: Days where $\text{ATR}_{14, i-1} > 66.7\text{th percentile}$.
4. **Evaluation**: Tests are run within each tercile. Gate 4 passes if $r_{\text{rb}} > 0$ across all three terciles.

---

## 20. TIMEFRAME ASYMMETRY RESOLUTION

As established in §9, the dataset registry exhibits structural timeframe asymmetry across symbols:
- XAUUSD: 1M, 5M, 15M, 1H, 4H (5)
- EURUSD: 1M, 5M (2)
- GBPUSD: 5M, 15M, 1H, 4H (4)
- USDJPY: 15M, 1H, 4H (3)

**Crucial Finding**: The intersection of available timeframes across all four symbols is **empty** ($\{1M, 5M\} \cap \{15M, 1H, 4H\} = \emptyset$). It is mathematically impossible to define a single common timeframe shared by all four symbols without downloading new external data (which is strictly prohibited).

### Evaluated Design Options
- **Option A (All Native Timeframes)** [RECOMMENDED]:
  - Test all available valid intraday datasets natively.
  - Evaluate Gate 2 (Timeframe Stability) within each symbol independently across its available scales.
- **Option B (Pairwise Common Subsets)**:
  - Form secondary comparison subsets:
    - 5M subset: XAUUSD, EURUSD, GBPUSD (3 symbols).
    - 15M / 1H subset: XAUUSD, GBPUSD, USDJPY (3 symbols).
- **Option C (Restrict to 1-Timeframe per Symbol)**:
  - Artificially drops datasets to achieve 1 dataset per symbol. Rejected due to severe data loss.

*Recommendation*: Adopt Option A for primary confirmatory testing, supplemented by Option B in secondary analysis.

---

## 21. SCIENTIFIC CLAIM FIREWALL

R002 enforces an inviolable firewall separating observational market physics from commercial trading claims:

```
+-----------------------------------------------------------------------------+
|                         SCIENTIFIC CLAIM FIREWALL                            |
+-----------------------------------------------------------------------------+
| 1. OBSERVATIONAL FINDINGS != TRADING STRATEGIES                             |
|    Evidence of systematic volatility expansion DOES NOT imply the existence |
|    of a profitable trading strategy, edge, or positive expected value (EV). |
|                                                                             |
| 2. ZERO BACKTESTING / PnL CLAIMS                                            |
|    R002 shall not compute, report, or optimize Sharpe ratios, returns,       |
|    drawdowns, win rates, or simulated trade executions.                      |
|                                                                             |
| 3. NO EXECUTION ASSUMPTIONS                                                 |
|    R002 models realized bar ranges without assuming bid-ask spread costs,   |
|    slippage, market impact, broker commissions, or liquidity consumption.   |
|                                                                             |
| 4. STRICT SCIENTIFIC LEXICON                                                |
|    Authorized: "heterogeneity", "realized range", "directional contrast",   |
|    "scale invariance", "rank-biserial correlation".                         |
|    Prohibited: "alpha", "profitability", "edge", "arbitrage", "entry/exit",  |
|    "optimal trading window".                                                |
+-----------------------------------------------------------------------------+
```

---

## 22. REPRODUCIBILITY CONTRACT & MACHINE PROVENANCE

Every R002 execution must satisfy complete deterministic reproducibility:
1. **Deterministic Seeds**: Random seed $S = 42$ pinned for all bootstrap sampling.
2. **Deterministic Sorts**: Lexicographical dataset ordering and stable rank sorting.
3. **Environment Provenance**: Python 3.12+ 64-bit on Windows x64; exact pinned packages (`numpy`, `scipy`, `polars`, `pyarrow`).
4. **Cryptographic Authentication**: SHA-256 validation of all input Parquet files against `dataset_registry.yaml` prior to execution.
5. **Artifact Immutability**: All empirical outputs committed to version-controlled JSON and Markdown reports with full machine metadata.

---

## 23. RATIFIED METHODOLOGY DECISIONS TABLE

The following 16 methodology decisions have been formally RATIFIED by the human reviewer and are now BINDING.

| Decision ID | Topic | Ratified Specification | Alternative Considered | Recommendation | Scientific Consequence | Ratification Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **D-R002-01** | Research Question Framing | Pre-specified Directional Hierarchy (Candidate 1) | Neutral Pairwise Decomposition (Candidate 2) | Candidate 1 | Explicitly frames London $\ge$ NY > Asian as an *a priori* hypothesis, not an established fact. | **RATIFIED** |
| **D-R002-02** | Primary Volatility Estimator | Normalized Session Range: $(H - L) / O$ | Log-Range $\ln(H/L)$ or ATR-Normalized Range | NSR $(H-L)/O$ | Preserves mathematical lineage with R001; non-parametric and scale-free. | **RATIFIED** |
| **D-R002-03** | Wilcoxon Alternative Directionality | Directional (one-sided) for $L>A$ and $NY>A$; Two-sided for $L-NY$ | Two-sided across all three contrasts | Directional for $L>A, NY>A$; Two-sided for $L-NY$ | One-sided maximizes power for expected liquidity expansions; two-sided is conservative. | **RATIFIED** |
| **D-R002-04** | Statistical Unit & Aggregation | Daily Block Triplet $D_i = \langle s_1, s_2, s_3 \rangle$ | Unpaired Session Pooling | Matched Daily Block Triplet | Prevents intraday pseudo-replication and autocorrelation. Indivisible unit. | **RATIFIED** |
| **D-R002-05** | Multiple Testing Governance | Unified Holm-Bonferroni FWER at $\alpha = 0.01$ | Split Family by Contrast or FDR (BH) | Unified Holm-Bonferroni FWER | Stringent FWER control across all confirmatory tests. Prevents cherry-picking. | **RATIFIED** |
| **D-R002-06** | Effect Size Standard | Rank-Biserial Correlation ($r_{\text{rb}}$) + BCa 95% CI | Cohen's $d$ or Median Difference only | $r_{\text{rb}}$ + BCa 95% CI | Standardized, non-parametric effect size bounded in $[-1, +1]$. Directly signed. | **RATIFIED** |
| **D-R002-07** | 4H Dataset Eligibility | Option A: Excluded from Confirmatory ($N=11, M=33$) | Option B: Included in Confirmatory ($N=14, M=42$) | Option A (Relegate 4H to Secondary) | 4H bars provide only 2 bars/session (marginal range resolution). Secondary testing preserves data. | **RATIFIED** |
| **D-R002-08** | Temporal Split Definition | 50/50 Chronological Daily Block Split (Post-Filter) | Calendar-date fixed split | 50/50 Post-Filter Block Split | Ensures exact equal sample size ($N_1 = N_2$) and statistical power in both eras. | **RATIFIED** |
| **D-R002-09** | Hierarchy Acceptance Rule | Pattern 3: Dual Peak Dominance ($L>A$ and $NY>A$ significant; $L-NY$ empirical) | Pattern 1: Strict Complete Ordering ($L>NY>A$ mandatory) | Pattern 3 (Dual Peak Parity over Asia) | Accounts for asset-class differences between European (EUR/GBP) and American (Metals/JPY) flows. | **RATIFIED** |
| **D-R002-10** | Robustness Gate 1 Definition | Concordant sign ($r_{\text{rb}} > 0$) in 4/4 symbols (100%) with $p_{\text{adj}} < 0.01$ | 3/4 symbols (75%) | 4/4 symbols (100%) | Guarantees universal cross-asset generalization across FX and Metals. Fail-closed on missing symbols. | **RATIFIED** |
| **D-R002-11** | Robustness Gate 2 Definition | Concordant sign ($r_{\text{rb}} > 0$) in $\ge 80\%$ of timeframes per symbol | $\ge 66\%$ of timeframes | $\ge 80\%$ of native timeframes | Mathematically requires 100% concordance for EUR, GBP, JPY due to small native counts ($K \le 3$). | **RATIFIED** |
| **D-R002-12** | Sample Size Floor Policy | Operational validity floor $N_r \ge 100$ valid trading days | Mathematical minimum $N_r \ge 20$ for normal approximation | Operational floor $N_r \ge 100$ | $N_r \ge 100$ floor prevents unpowered asymptotic testing. Clearly labeled as operational policy. | **RATIFIED** |
| **D-R002-13** | Bootstrap Architecture & Degeneracy | 5-day Stationary Block BCa Bootstrap ($B=2,000$); Degenerate jackknife $\implies$ CI NOT_AVAILABLE | Naive i.i.d. Bootstrap; Silent fallback to percentile | 5-day Block BCa; No silent substitution | Preserves multi-day volatility clustering; fail-closed on degenerate bootstrap variance. | **RATIFIED** |
| **D-R002-14** | Trading-Day Session Completeness Rule | Drop block if any session missing $\ge 20\%$ expected bars ($\ge 80\%$ coverage) | Any observed bars present ($\ge 1$ bar, inheriting R001 `has_all_sessions`) | 80% Session Coverage Rule | Operational filter ensuring reliable session range. Rejects hollow sessions. Zero imputation. | **RATIFIED** |
| **D-R002-15** | Robustness Gate 3 Passing Standard & Sample Floor | 50/50 chronological split; $L > A$ contrast; Both Era 1 and Era 2 require $r_{\text{rb}} > 0$ and raw one-sided $p < 0.01$; $N_{\text{era}} \ge 50$ floor | Calendar split; Asymmetric split; Sign-only consistency without p-value threshold | 50/50 split, $r_{\text{rb}} > 0 \land p < 0.01$ in both eras, $N_{\text{era}} \ge 50$ | Enforces historical stationarity of session volatility expansion without fabricating p-values under low samples. | **RATIFIED** |
| **D-R002-16** | Robustness Gate 4 Macro Volatility Regime Standard | Lag-1 ATR(14) daily terciles (Low, Mid, High); $L > A$ contrast; Requires $r_{\text{rb}} > 0$ across all 3 terciles; $N_{\text{tercile}} \ge 30$ floor; Zero independent p-value requirement | Fixed ATR thresholds; In-sample lookahead ATR; Independent p-value requirement across terciles | Lag-1 ATR(14) terciles, $r_{\text{rb}} > 0$ across all 3 terciles, $N_{\text{tercile}} \ge 30$ | Causal, zero-lookahead regime definition; validates effect invariance to macro volatility stress without multiplicity dilution. | **RATIFIED** |

---

## 24. EXPLICIT NON-GOALS

The following activities are strictly prohibited and declared **OUT OF SCOPE** for R002:

1. **NO Trading Strategy Development**: Zero generation of session breakout, momentum, or mean-reversion rules.
2. **NO Signal Generation or Alpha Formulation**: Zero indicator creation or entry/exit threshold optimization.
3. **NO Backtesting or PnL Simulation**: Zero simulation of equity curves, Sharpe ratios, or drawdown statistics.
4. **NO Execution Cost Modeling**: Zero modeling of spread capture, slippage, market impact, or latency.
5. **NO Machine Learning / Predictive Models**: Zero training of predictive models or feature importance ranking.
6. **NO Broker Integration**: Zero connectivity to MetaTrader 5 or live/demo broker accounts.
7. **NO External Data Acquisition**: Zero downloading of new market data; strictly restricted to the 14 verified Parquet files.
8. **NO External LLM API Calls**: Zero runtime dependencies on commercial LLMs.

---

## 25. R002 PHASED EXECUTION ROADMAP

Following human ratification of this dossier, R002 advances across five sequential, audited phases:

```
[ PHASE 0: DESIGN & AUDIT ] (COMPLETED)
  - Deliverables: docs/research/R002_METHODOLOGY_DOSSIER.md
  - Gate: Human ratification of Decisions D-R002-01 through D-R002-14 (RATIFIED)
            |
            v
[ PHASE 1: ARCHITECTURE & SYNTHETIC TESTING ] (COMPLETED)
  - Implement src/athena/research/r002/ modules (paired tests, effect sizes, Holm step-down)
  - Comprehensive unit test suite in tests/research/r002/
  - Gate: 100% tests pass, mypy strict clean, ruff clean (PASSED)
            |
            v
[ PHASE 2: SYNTHETIC VALIDATION & DRY RUN ] (COMPLETED)
  - End-to-end dry run on synthetic data with known injected hierarchies
  - Validate BCa bootstrap convergence, Pratt sensitivity, and tie corrections
  - Gate: Zero statistical anomalies on synthetic ground truth (PASSED)
            |
            v
[ PHASE 3: PRE-FLIGHT AUDIT & REAL-CORPUS EXECUTION ] (COMPLETED)
  - Formal human authorization for Mode B real-corpus execution (AUTHORIZED)
  - Execute against verified Parquet datasets (M=33 confirmatory tests)
  - Deliverables: artifacts/r002_empirical_results.json, artifacts/r002_empirical_report.md
            |
            v
[ PHASE 4: INDEPENDENT SCIENTIFIC AUDIT & CLOSURE ] (COMPLETED)
  - Independent post-execution scientific audit: PASS WITH SCIENTIFIC QUALIFICATIONS
  - Final deliverables:
    * docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md
    * docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md
```

---

## 26. POST-EXECUTION SCIENTIFIC AUDIT QUALIFICATIONS & FINAL CLOSURE

On 2026-09-15, an independent forensic scientific audit was concluded for the Mode B execution (`Execution ID: R002_MODE_B_1789443213`):
- **Audit Deliverable**: [`docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md`](file:///D:/Athena/docs/research/R002_POST_EXECUTION_SCIENTIFIC_AUDIT.md)
- **Final Summary Deliverable**: [`docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md`](file:///D:/Athena/docs/research/R002_FINAL_SCIENTIFIC_SUMMARY.md)
- **Scientific Audit Verdict**: **PASS WITH SCIENTIFIC QUALIFICATIONS**

### 26.1 Binding Scientific Qualifications

1. **Gate 2 Interpretation (Multi-Resolution Extremum Consistency)**:
   - The numerical calculation of Gate 2 (D-R002-11, D-R002-13) and its 100% concordance result remain valid and unchanged.
   - However, the independent audit established that Normalized Session Range ($\text{NSR} = (\max(H) - \min(L)) / \text{Open}$) over fixed 8-hour windows is mathematically invariant under candle aggregation whenever data is complete.
   - Therefore, Gate 2 is formally reclassified from an empirical test of physical "timeframe scale invariance" to a **non-independent computational diagnostic of extremum consistency under candle discretization**.
2. **Secondary 4H Exploratory Bounds**:
   - The 3 4H datasets ($M=9$ tests) remain quarantined from the confirmatory Holm family.
   - Results are directionally consistent with finer-resolution data, but constitute secondary exploratory evidence rather than confirmatory proof of macroscopic scale invariance.
3. **DEF-R002-04 (Day-0 ATR Boundary Initialization)**:
   - Day $i=0$ ATR fallback uses contemporaneous $TR_0$ as a single boundary condition (< 0.2% of sample). This is retained without retroactive data perturbation. Future programs will employ pre-sample causal warm-up.
4. **Epistemological Claim Firewall**:
   - Trading strategy profitability, directional predictability, commercial alpha, and market efficiency claims remain strictly untestable from observational range data and are explicitly excluded from R002 findings.

With all 16 governance decisions (`D-R002-01` through `D-R002-16`) upheld and post-execution qualifications formally recorded, **ATHENA Research Program R002 is scientifically concluded**.

---
*END OF ATHENA R002 METHODOLOGY DOSSIER — RATIFIED BY HUMAN — SCIENTIFICALLY CONCLUDED*
