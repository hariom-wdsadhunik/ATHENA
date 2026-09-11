# ATHENA Research Program R001 — Methodology Annex
## Operational Specification for Family B, Family C, and Robustness
**Document Version**: 1.0.0  
**Ratification Date**: 2026-09-11  
**Authority Reference**: Human Ratification Decisions (B-DEC-01, B-DEC-02, C-DEC-01, R-DEC-01, R-DEC-02, B-GAP-01, B-GAP-02, C-GAP-01, C-GAP-02, C-GAP-03)  
**Parent Specification**: `docs/research/R001_MARKET_SESSION_STRUCTURE.md` (Frozen Baseline)  
**Governance State**: RATIFIED FOR IMPLEMENTATION SPECIFICATION — REAL-CORPUS INFERENCE REMAINS LOCKED (REAL INFERENCE = 0)

---

## 1. Governance Hierarchy & Document Status

This Methodology Annex serves as the definitive operational specification for the empirical evaluation of:
1. **Family B**: Secondary Inter-Session Transitions ($M = 42$ units, Benjamini-Hochberg FDR control at $q^* = 0.05$).
2. **Family C**: Exploratory Follow-Through & Boundary Sensitivity Analysis (strictly descriptive, non-inferential).
3. **Robustness Architecture**: Discrete 4-Gate Evaluation Framework mapped to Section 10 Decision Categories.

### Tripartite Authority Framework
To ensure complete transparency and prevent retrospective alteration of the scientific record, every methodological component is classified into exactly one of three categories:
- **[FROZEN SPECIFICATION]**: Rules originating directly from `docs/research/R001_MARKET_SESSION_STRUCTURE.md`. Inviolable without formal specification deprecation.
- **[HUMAN-RATIFIED INTERPRETATION]**: Binding methodology decisions made by the human authority closing specification gaps identified during forensic audits.
- **[ENGINEERING IMPLEMENTATION DETAIL]**: Numerical, data-contract, and algorithmic protections implemented in Python to ensure fail-closed execution without altering statistical definitions.

---

## 2. Family B Operational Specification (Secondary Transitions)

### 2.1 Research Question & Mathematical Contract
- **Research Question [HUMAN-RATIFIED INTERPRETATION: B-DEC-01 = A]**:  
  *Does the net directional sign of session $t$ statistically condition the net directional sign of subsequent session $t+1$?*
- **Statistical Unit [FROZEN SPECIFICATION §7]**:  
  Sequential adjacent session pair $(S_{t, i}, S_{t+1, i})$ observed on trading day $D_i$ (or cross-day $D_i \to D_{i+1}$ for New York $\to$ Asia).
- **Canonical Transition Pairs [FROZEN SPECIFICATION §7]**:
  1. `Asia -> London` (within same UTC calendar day $D_i$)
  2. `London -> New York` (within same UTC calendar day $D_i$)
  3. `New York -> Asia` (cross-day: New York on day $D_i$, Asian session on day $D_{i+1}$)
- **Variable Definitions [HUMAN-RATIFIED INTERPRETATION: B-DEC-01 = A]**:
  - Independent Variable $X_t = \text{Sign}(\text{Close}_{S_t} - \text{Open}_{S_t}) \in \{-1, +1\}$ (Down vs. Up)
  - Dependent Variable $Y_{t+1} = \text{Sign}(\text{Close}_{S_{t+1}} - \text{Open}_{S_{t+1}}) \in \{-1, +1\}$ (Down vs. Up)
- **Hypotheses [HUMAN-RATIFIED INTERPRETATION: B-DEC-01 = A]**:
  - $H_0$: The directional distribution of session $t+1$ is statistically independent of session $t$ direction:
    $$P(Y_{t+1} = j \mid X_t = i) = P(Y_{t+1} = j) \quad \forall i, j \in \{-1, +1\}$$
  - $H_1$: Directional distribution of session $t+1$ depends on session $t$ direction:
    $$P(Y_{t+1} = j \mid X_t = i) \neq P(Y_{t+1} = j)$$

### 2.2 Boundary Conditions & Data Exclusion Rules
- **Zero-Return Handling [HUMAN-RATIFIED INTERPRETATION: B-DEC-02 = A]**:
  Sessions where $\text{Close} == \text{Open}$ (net return = 0.0) are excluded **pairwise** from the $2 \times 2$ contingency table. The count of excluded flat observations ($N_{\text{zero}}$) MUST be recorded in the result metadata. Zero sessions must never be assigned to Up/Down based on previous tick or arbitrary threshold.
- **Weekend Exclusion Rule [HUMAN-RATIFIED INTERPRETATION: B-DEC-02 = A]**:
  Friday New York $\to$ Monday Asia transitions are strictly **EXCLUDED**. Weekend non-trading intervals span ~48 hours of macro and geopolitical drift, violating the stationary adjacent session timing contract.
- **Non-Consecutive Session Exclusion [HUMAN-RATIFIED INTERPRETATION: B-DEC-02 = A]**:
  Any session transition with a non-consecutive trading gap (e.g. midweek holiday closure where Tuesday NY is followed by Thursday Asia) is strictly **EXCLUDED**. Only transitions where $D_{i+1} - D_i = 1 \text{ day}$ are admitted for Transition 3.
- **Missing Bar Threshold [ENGINEERING IMPLEMENTATION DETAIL]**:
  If either session in a candidate pair contains fewer bars than the minimum required threshold for that timeframe ($N_{\text{bars}} < N_{\text{min\_required}}$), the pair is excluded pairwise. No forward-filling, backward-filling, or zero-imputation is permitted.
- **Absolute PBER Prohibition [HUMAN-RATIFIED INTERPRETATION: B-DEC-02 = A]**:
  Family B must **NEVER** use Post-Breakout Expansion Ratio (PBER) as a dependent variable. A non-breakout session has undefined PBER (`NO_BREAKOUT` $\neq$ `PBER = 0`). Family B is strictly an unconditional session directional transmission test.

### 2.3 Statistical Test & Multiplicity Architecture
- **Sample Size Threshold [HUMAN-RATIFIED INTERPRETATION: B-GAP-01]**:
  No arbitrary minimum sample size (e.g. $N \ge 30$) is imposed. The test is executed whenever mathematically valid (i.e. table sum $N > 0$ and all row/column marginal totals $> 0$). If marginal totals are zero or data is missing, the engine returns `status = StatisticalResultStatus.INSUFFICIENT_DATA`, $p_{\text{raw}} = 1.0$, and does not fabricate empirical evidence.
- **Primary Statistical Test [HUMAN-RATIFIED INTERPRETATION: B-GAP-02]**:
  - Default: **Pearson's Chi-Square Test with Yates' continuity correction** ($df = 1$).
  - Exact Fallback: If **ANY** expected cell count $E_{ij} = (R_i \cdot C_j) / N < 5.0$, the **two-tailed Fisher's Exact Test** is used as the sole primary test.
- **Effect Size & Association Metrics [HUMAN-RATIFIED INTERPRETATION: B-GAP-02]**:
  - Primary Effect Size: **Odds Ratio ($\text{OR}$)**:
    $$\text{OR} = \frac{O_{11} \cdot O_{-1,-1}}{O_{1,-1} \cdot O_{-1,1}}$$
  - Zero-Cell Correction: If any cell in the $2 \times 2$ table is zero, apply the **Haldane-Anscombe correction** ($+0.5$ added to all 4 cells) for calculating $\text{OR}$ and its standard error. This is descriptive only and does NOT alter the primary $p$-value.
  - Confidence Interval: 95% CI for $\ln(\text{OR})$ using Woolf's asymptotic variance, exponentiated back to the odds ratio scale.
  - Secondary Association Metric: **$\phi$ (Phi) Coefficient**:
    $$\phi = \frac{O_{11} O_{-1,-1} - O_{1,-1} O_{-1,1}}{\sqrt{(O_{11}+O_{1,-1})(O_{-1,1}+O_{-1,-1})(O_{11}+O_{-1,1})(O_{1,-1}+O_{-1,-1})}} \in [-1.0, 1.0]$$
- **Multiplicity Accounting [FROZEN SPECIFICATION §7 & B-GAP-02]**:
  - Scope: 14 Datasets $\times$ 3 Transition Pairs = exactly **42 Secondary Experiment Units**.
  - Exactly **ONE** primary raw $p$-value per transition pair per dataset.
  - Control Method: **Benjamini-Hochberg (BH) False Discovery Rate (FDR)** at target significance threshold $q^* = 0.05$ across fixed $M = 42$.
  - Non-valid units (`INSUFFICIENT_DATA`) participate in ranking with placeholder $p = 1.0$ and are strictly prohibited from rejecting $H_0$.

---

## 3. Family C Operational Specification (Exploratory & Sensitivity)

### 3.1 Role & Scientific Demarcation
- **Descriptive Status [HUMAN-RATIFIED INTERPRETATION: C-DEC-01 = A]**:  
  Family C is strictly exploratory, descriptive, and diagnostic.
  - **NO** hypothesis testing.
  - **NO** inferential $p$-values.
  - **NO** family alpha ($\alpha$) or FDR thresholds ($q^*$).
  - **NO** binary "statistically significant" / "accepted" / "rejected" claims.
  - **Firewall Invariant**: Family C findings CANNOT overturn, alter, upgrade, or resurrect Family A confirmatory conclusions.

### 3.2 Post-Breakout Expansion Sensitivity (Multi-Horizon PBER)
- **Authorized Horizons [FROZEN SPECIFICATION §7 & C-DEC-01 = A]**:  
  Sensitivity of post-breakout follow-through is evaluated at **exactly 1 hour and 4 hours** post-breakout:
  - $\text{PBER}_{1\text{h}}$: Expansion over $[t_{\text{break}}, t_{\text{break}} + 1\text{h}]$
  - $\text{PBER}_{4\text{h}}$: Expansion over $[t_{\text{break}}, t_{\text{break}} + 4\text{h}]$
- **Primary H5 Separation [FROZEN SPECIFICATION §5 & §7]**:  
  The 2-hour PBER horizon ($\text{PBER}_{2\text{h}}$) remains the sole primary confirmatory horizon under Family A ($H_5$). It must not be converted into an exploratory metric.
- **Forbidden Horizons [HUMAN-RATIFIED INTERPRETATION: C-DEC-01 = A]**:  
  The 3-hour horizon proposed in earlier drafts was ungrounded and is strictly **FORBIDDEN**.
- **Descriptive Outputs [HUMAN-RATIFIED INTERPRETATION: C-GAP-03]**:  
  Family C reports sample size of qualifying breakouts, median $\text{PBER}(1\text{h})$, median $\text{PBER}(2\text{h})$ (contextual from H5), median $\text{PBER}(4\text{h})$, and Hodges-Lehmann median difference $\Delta \text{PBER}$.
- **Censoring & Non-Breakout Rule [FROZEN SPECIFICATION §5.4-5.5]**:  
  Sessions without breakouts remain `NO_BREAKOUT` (`PBER = None`). Overlapping windows crossing session starts are censored. Incomplete horizons crossing weekend closures are marked `UNAVAILABLE`.

### 3.3 Boundary Perturbation Sensitivity
- **Timeframe Scope [HUMAN-RATIFIED INTERPRETATION: C-GAP-01]**:  
  Boundary perturbation is evaluated strictly on the **highest-resolution native timeframe available per symbol**:
  - `XAUUSD` $\to$ **1M**
  - `EURUSD` $\to$ **1M**
  - `GBPUSD` $\to$ **5M**
  - `USDJPY` $\to$ **15M**  
  (No synthetic interpolation or manufacturing of missing timeframes).
- **Target Hypotheses [HUMAN-RATIFIED INTERPRETATION: C-GAP-02]**:  
  Perturbation analysis applies strictly to:
  1. **$H_1$ (Normalized Session Range)**: Sensitivity of Asian, London, and NY normalized ranges.
  2. **$H_4$ (Asian Range Breakout Rate)**: Sensitivity of London and NY closing breach frequencies.  
  (Hypotheses $H_2, H_3, H_5$ are NOT recalculated under shifted boundaries).
- **Perturbation Shifts [HUMAN-RATIFIED INTERPRETATION: C-GAP-01]**:  
  Boundaries are shifted by $\delta \in \{-60, -30, -15, +15, +30, +60\}$ minutes relative to canonical session UTC boundaries.
- **Preservation of Open Normalization [HUMAN-RATIFIED INTERPRETATION: C-GAP-03]**:  
  Alternative volatility estimators (Parkinson, Garman-Klass) are rejected. Frozen Open normalization $(H - L) / \text{Open}$ is strictly preserved.

---

## 4. Robustness Operational Specification (4 Discrete Gates)

### 4.1 Architecture & Decision Rules
Robustness is evaluated via a **Discrete 4-Gate Architecture** independently for each primary hypothesis $H_1, H_2, H_3, H_4, H_5$.
- **Prohibited Scoring [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  No continuous percentage score, no weighted index, and no radar chart composite.
- **Gate Statuses [ENGINEERING IMPLEMENTATION DETAIL]**:  
  Each gate returns strictly `PASS`, `FAIL`, or `NOT_EVALUABLE`. If evidence is missing, the engine returns `NOT_EVALUABLE` without collapsing to `FAIL`.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       DISCRETE 4-GATE ROBUSTNESS ARCHITECTURE               │
├─────────────────────────────────────────────────────────────────────────────┤
│ Gate 1: Symbol Generalization (Concordant on >= 3 of 4 Symbols)             │
│ Gate 2: Timeframe Scale Stability (Rank Order / Direction Preserved)        │
│ Gate 3: Temporal Stability (First 50% vs Second 50% of Days: Sign & +/-25%) │
│ Gate 4: Volatility Regime Stability (ATR(14) Lag-1 Terciles: Sign Preserved)│
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Gate 1: Symbol Generalization
- **Candidate Symbols [FROZEN SPECIFICATION §8.1]**:  
  `XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`.
- **Pass Criterion [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  The primary effect direction must be concordant across **$\ge 3$ of the 4 symbols**.
- **Missing Data Rule [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  If fewer than 4 symbols are evaluable for a hypothesis, report `NOT_EVALUABLE`.

### 4.3 Gate 2: Timeframe Scale Stability
- **Candidate Timeframes [FROZEN SPECIFICATION §8.2]**:  
  Available native timeframes represented in the corpus (`1M`, `5M`, `15M`, `1H`, `4H`).
- **Pass Criterion [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  The rank order or direction of the session effect must be preserved across available native timeframes for each symbol (e.g. for $H_1$: London range $>$ Asian range across all available timeframes).
- **Missing Data Rule [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  If multi-timeframe data is unavailable for evaluation, report `NOT_EVALUABLE`.

### 4.4 Gate 3: Temporal Stability (Sub-Period Half-Split)
- **Frozen Baseline Wording [FROZEN SPECIFICATION §8.3]**:  
  `"Sub-Period Half-Split: 2024 H1 vs 2025 H2. Effect size must preserve sign and remain within ±25% magnitude."`
- **Ratified Implementation Interpretation [HUMAN-RATIFIED INTERPRETATION: R-DEC-01 = B]**:  
  For each dataset, sorted unique trading days $D_1 \dots D_N$ are partitioned into:
  - **Sub-Period 1**: First 50% of trading days ($D_1 \dots D_{\lfloor N/2 \rfloor}$)
  - **Sub-Period 2**: Second 50% of trading days ($D_{\lfloor N/2 \rfloor + 1} \dots D_N$)
- **Scientific Rationale [HUMAN-RATIFIED INTERPRETATION: R-DEC-01 = B]**:  
  `XAUUSD` spans 2016–2026 (~10 years, ~3.6M bars). Applying literal 2024 H1 vs 2025 H2 would discard ~80% of historical gold data (~2,000 trading days). The dataset-relative split evaluates temporal persistence across the full empirical lifecycle of every dataset.
- **Dataset Stability Criterion [FROZEN SPECIFICATION §8.3]**:  
  Effect size $\theta$ must preserve sign ($\text{Sign}(\theta_{\text{sub1}}) == \text{Sign}(\theta_{\text{sub2}})$) and magnitude change must satisfy:
  $$\frac{|\theta_{\text{sub2}} - \theta_{\text{sub1}}|}{|\theta_{\text{sub1}}|} \le 0.25$$
- **Gate Aggregation Threshold [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  Gate 3 passes for a hypothesis if **$\ge 75\%$ of applicable datasets** satisfy the stability criterion.

### 4.5 Gate 4: Volatility Regime Stability
- **Metric Formulation [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  **Wilder's 14-day Average True Range ($\text{ATR}_{14}$)** calculated on completed UTC daily bars.
- **Warmup Period [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  The first 14 trading days of each dataset are excluded from regime segmentation to allow ATR initialization.
- **Mandatory Lag-1 Protection [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  Trading day $D_i$ is classified using $\text{ATR}_{14}(D_{i-1})$. Using current-day ATR is strictly prohibited to prevent lookahead leakage of intraday volatility into session regime classification.
- **Tercile Partition [FROZEN SPECIFICATION §8.4]**:  
  Days are partitioned into empirical terciles computed **independently per dataset**:
  - Low Volatility: Bottom 33.3% of $\text{ATR}_{14}$ days
  - High Volatility: Top 33.3% of $\text{ATR}_{14}$ days
- **Pass Criterion [HUMAN-RATIFIED INTERPRETATION: R-DEC-02 = A]**:  
  The primary effect direction must be preserved between Low and High volatility regimes (e.g. Asian compression does not invert to Asian expansion).

### 4.6 Section 10 Decision Framework Synthesis
The frozen decision framework table from Section 10 is applied directly to each primary hypothesis:

| Decision Category | Scientific Criteria [FROZEN SPECIFICATION §10] |
|---|---|
| **STRONG EVIDENCE** | $p < 0.01$ (Holm-Bonferroni FWER), Medium Effect Size ($\eta^2 \ge 0.06$ / Kendall's $W \ge 0.15$ / $\|r_{\text{rb}}\| \ge 0.30$), 95% CI excludes 0, **passes 3+ Robustness Gates**. |
| **MODERATE EVIDENCE** | $p < 0.01$, Small/Medium Effect Size, **passes 2 Robustness Gates**. |
| **WEAK / EXPLORATORY** | $p < 0.05$, Small Effect Size, or **fails sub-period stability check** (Gate 3). |
| **NO EVIDENCE** | $p \ge 0.05$ (Failure to reject null hypothesis). |
| **CONTRADICTED** | Statistically significant effect in opposite direction to hypothesis. |
| **NON-ROBUST** | Statistically significant overall, but **effect flips sign across sub-periods**. |

---

## 5. Absolute Governance Invariants & Execution Firewalls

1. **Frozen Specification Integrity**: `docs/research/R001_MARKET_SESSION_STRUCTURE.md` is frozen and must NOT be edited.
2. **Real-Corpus Inference Prohibition**: Real empirical inference count remains strictly **0**. Mode B execution is quarantined until explicit subsequent human command.
3. **Synthetic Fixtures Prerequisite**: All newly implemented engines (Family B, Family C, Robustness) must be fully validated against deterministic in-memory synthetic fixtures before any empirical run.
4. **Zero Model Invention**: No external LLM, agentic improvisation, or unratified statistical methods are permitted.
