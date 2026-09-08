# ATHENA Research Program R001 — Market Session Structure (Final Clarified Specification)

**Program ID:** R001  
**Program Name:** Intraday Market Session Structure & Regime Dynamics  
**Status:** FINAL REVISED RESEARCH SPECIFICATION (DESIGN PHASE ONLY)  
**Classification:** Institutional Quantitative Research Specification  
**Target Repository:** `D:\Athena`  
**Revision Version:** v3.1.0 (H5 Asian-Range & Follow-Through Clarification)  

---

## 1. Unit Hierarchy & Block Structure

To maintain strict statistical rigor, R001 explicitly defines its hierarchical data structure. Intraday session observations occurring within the same trading day are inherently correlated repeated measurements.

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                          STATISTICAL UNIT HIERARCHY                         │
├─────────────────────────────────────────────────────────────────────────────┤
│ 1. Statistical Unit (Blocking Unit): TRADING DAY (D_i)                       │
│    A single 24-hour UTC calendar day.                                       │
│                                                                             │
│ 2. Observation Unit: SESSION WINDOW                                         │
│    Individual 8-hour analytical windows (Asian, London, NY) within D_i.      │
│                                                                             │
│ 3. Experimental Unit: DATASET x HYPOTHESIS                                  │
│    A single intraday dataset configuration (e.g. DS_METALS_XAUUSD_5M_V6 x H1). │
│                                                                             │
│ 4. Inferential Test Family: PRE-REGISTERED TESTING FAMILY                    │
│    Collections of related inferential claims subject to FWER/FDR control.    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Research Question Hierarchy

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PRIMARY RESEARCH QUESTION                           │
│                                                                             │
│ "Do the predefined UTC analytical session windows exhibit statistically and │
│  practically significant differences in intraday market behavior when       │
│  controlling for intra-day trading-day blocking structure?"                 │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       SECONDARY ROBUSTNESS QUESTION                         │
│                                                                             │
│ "Are any observed session effects materially robust across symbols,         │
│  timeframes, historical years, and volatility regimes?"                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Registered Intraday Dataset Scope

Research Program R001 operates exclusively on the verified, registered MT5 historical datasets in `datasets/dataset_registry.yaml`. Daily (`1D`) datasets are **EXCLUDED** from intraday session studies.

### Eligible Intraday Dataset Scope (14 Datasets)

| Symbol | Timeframe | Dataset ID | Rows | Start (UTC) | End (UTC) | SHA256 (Parquet) | Registry Status | R001 Eligibility |
|:---:|:---:|---|:---:|:---:|:---:|---|:---:|:---:|
| **XAUUSD** | 1M | `DS_METALS_XAUUSD_1M_V1` | 3,489,299 | 2016-08-08 | 2026-07-15 | `7eae14a3fb81820b...` | EXCELLENT | **ELIGIBLE** |
| **XAUUSD** | 5M | `DS_METALS_XAUUSD_5M_V6` | 698,442 | 2016-08-08 | 2026-07-15 | `c72d1a06dea00c10...` | EXCELLENT | **ELIGIBLE** |
| **XAUUSD** | 15M | `DS_METALS_XAUUSD_15M_V5` | 233,875 | 2016-08-08 | 2026-07-15 | `394319e7c715dd3b...` | EXCELLENT | **ELIGIBLE** |
| **XAUUSD** | 1H | `DS_METALS_XAUUSD_1H_V5` | 58,508 | 2016-08-08 | 2026-07-15 | `7d8b2c5b832a97f9...` | GOOD | **ELIGIBLE** |
| **XAUUSD** | 4H | `DS_METALS_XAUUSD_4H_V5` | 15,339 | 2016-08-08 | 2026-07-15 | `038f69a48af1c556...` | GOOD | **ELIGIBLE** |
| **EURUSD** | 1M | `DS_FOREX_EURUSD_1M_V3` | 874,893 | 2024-01-02 | 2026-05-11 | `9f2c46f78499477c...` | EXCELLENT | **ELIGIBLE** |
| **EURUSD** | 5M | `DS_FOREX_EURUSD_5M_V5` | 175,111 | 2024-01-02 | 2026-05-11 | `f2e0027976bead5f...` | EXCELLENT | **ELIGIBLE** |
| **GBPUSD** | 5M | `DS_FOREX_GBPUSD_5M_V4` | 166,378 | 2024-01-02 | 2026-03-27 | `b63f9f40969272ce...` | EXCELLENT | **ELIGIBLE** |
| **GBPUSD** | 15M | `DS_FOREX_GBPUSD_15M_V4` | 55,475 | 2024-01-02 | 2026-03-27 | `96824b9c2c781822...` | EXCELLENT | **ELIGIBLE** |
| **GBPUSD** | 1H | `DS_FOREX_GBPUSD_1H_V4` | 13,877 | 2024-01-02 | 2026-03-27 | `69a3024547bfe264...` | EXCELLENT | **ELIGIBLE** |
| **GBPUSD** | 4H | `DS_FOREX_GBPUSD_4H_V4` | 3,477 | 2024-01-02 | 2026-03-27 | `4dfff57fb2b01e21...` | EXCELLENT | **ELIGIBLE** |
| **USDJPY** | 15M | `DS_FOREX_USDJPY_15M_V4` | 58,398 | 2024-01-02 | 2026-05-11 | `fde825af985d431f...` | EXCELLENT | **ELIGIBLE** |
| **USDJPY** | 1H | `DS_FOREX_USDJPY_1H_V4` | 14,608 | 2024-01-02 | 2026-05-11 | `484aec74a503ec56...` | EXCELLENT | **ELIGIBLE** |
| **USDJPY** | 4H | `DS_FOREX_USDJPY_4H_V4` | 3,661 | 2024-01-02 | 2026-05-11 | `aa4fa2883fa3832b...` | EXCELLENT | **ELIGIBLE** |

---

## 4. Analytical UTC Session Definitions

```text
00:00:00 UTC                 08:00:00 UTC                 16:00:00 UTC                 24:00:00 UTC
     │                            │                            │                            │
     ├────────────────────────────┼────────────────────────────┼────────────────────────────┤
     │   ASIAN ANALYTICAL WINDOW  │  LONDON ANALYTICAL WINDOW  │  NEW YORK ANALYTICAL WINDOW│
     │      (00:00 - 07:59)       │      (08:00 - 15:59)       │      (16:00 - 23:59)       │
     └────────────────────────────┴────────────────────────────┴────────────────────────────┘
```

1. **Asian Window**: `00:00:00 UTC <= timestamp < 08:00:00 UTC` (8 Hours)
2. **London Window**: `08:00:00 UTC <= timestamp < 16:00:00 UTC` (8 Hours)
3. **New York Window**: `16:00:00 UTC <= timestamp < 24:00:00 UTC` (8 Hours)

---

## 5. Primary Hypotheses (H1 through H5)

---

### Hypothesis H1: Session Volatility Differentiation
- **Dependent Variable**: Normalized Session Range ($\text{NSR}_{s, i} = \frac{\text{High}_{s, i} - \text{Low}_{s, i}}{\text{ATR}_{14}(t_{\text{start}, i})}$).
- **Blocking Unit**: Trading Day $D_i$.
- **Primary Test**: Non-parametric **Friedman Test** (repeated-measures ANOVA on ranks blocked by $D_i$).
- **Post-Hoc Pairwise**: Nemenyi Test / Paired Wilcoxon Signed-Rank tests with Holm-Bonferroni adjustment.
- **Effect Size & CI**: **Kendall's $W$** with 95% block-bootstrapped CIs.

---

### Hypothesis H2: Intraday Directional Persistence
- **Dependent Variable**: Session Directional Efficiency Ratio ($\text{SDER}_{s, i} = \frac{|\text{Close}_{s, i} - \text{Open}_{s, i}|}{\text{High}_{s, i} - \text{Low}_{s, i}}$).
- **Blocking Unit**: Trading Day $D_i$.
- **Primary Test**: **Friedman Test** comparing matched $\text{SDER}$ triplets across trading days.
- **Effect Size & CI**: **Kendall's $W$** with 95% block-bootstrapped CIs.

---

### Hypothesis H3: Intra-Session Price Reversal Frequency
- **Dependent Variable**: Binary Reversal Indicator ($\mathbb{I}_{\text{Rev}, s, i} \in \{0, 1\}$).
- **Blocking Unit**: Trading Day $D_i$.
- **Primary Test**: **Cochran's Q Test** for matched binary proportions across the 3 session groups.
- **Post-Hoc Pairwise**: Pairwise **McNemar's Tests** with Holm-Bonferroni adjustment.
- **Effect Size & CI**: **Cramér's $V$** and Odds Ratios with 95% CIs.

---

### Hypothesis H4: Breakout Frequency Across Analytical Sessions
- **Dependent Variable**: Asian Reference Range Breakout Indicator ($\mathbb{I}_{\text{Break}, s, i} \in \{0, 1\}$).
- **Primary Test**: **Cochran's Q Test** comparing breakout frequency across Asian, London, and New York windows.
- **Secondary Pairwise Comparisons**: McNemar's Tests on pre-specified pairs (Asian vs London, Asian vs NY, London vs NY) with Holm-Bonferroni correction.

---

### Hypothesis H5: Post-Breakout Continuation & Follow-Through (Detailed Clarification)

#### 1. Asian Range Completion Rule
The Asian analytical range is constructed strictly from bars inside `00:00:00 UTC <= timestamp < 08:00:00 UTC`. The completed Asian High ($H_{\text{Asian}, i}$) and Low ($L_{\text{Asian}, i}$) become available **ONLY at 08:00:00 UTC** when the Asian window closes. 

**Safety Invariant**: Bars inside the Asian window (00:00–08:00 UTC) cannot be tested for breaking their own incomplete range. Zero Asian session bars can be classified as Asian range breakouts.

#### 2. Eligible Sessions for H5
Because the Asian range is completed only at 08:00:00 UTC, the eligible analytical sessions for H5 Asian-range breakout follow-through analysis are:
$$\text{London Window (08:00–16:00 UTC)} \quad \text{vs.} \quad \text{New York Window (16:00–24:00 UTC)}$$
H5 is explicitly a **London vs. New York conditional comparison** (Asian is excluded as the reference range generator).

#### 3. Breakout Event Definition & Determinism
- **Reference Range**: Completed $H_{\text{Asian}, i}$ and $L_{\text{Asian}, i}$.
- **First Eligible Bar**: First bar $t$ with timestamp $\ge 08:00:00 \text{ UTC}$.
- **Closing Breach Condition**: $\text{Close}_t > H_{\text{Asian}, i}$ (Upside Breakout) or $\text{Close}_t < L_{\text{Asian}, i}$ (Downside Breakout).
- **1-Event-per-Session Rule**: At most **1 primary breakout event per session per trading day** (the first qualifying closing breach bar in that session). Subsequent qualifying bars in the same session are ignored.
- **Non-Breakout Sessions**: If no closing bar breaches $H_{\text{Asian}, i}$ or $L_{\text{Asian}, i}$ in a session, its event status is `NO_BREAKOUT` (`None`).
- **Ambiguous Breaches**: If a single bar breaches both High and Low, the side with larger closing distance is selected; if equal, the event is excluded as ambiguous.

#### 4. Follow-Through Metrics & Ex-Post Classification
- **Observation Horizon**: Fixed 2-hour window post-breakout ($t_{\text{break}} \dots t_{\text{break}} + 2\text{h}$).
- **Post-Breakout Expansion Ratio (PBER)**:
  $$\text{PBER} = \frac{\text{Directional Distance Cleared Post-Breakout over 2h}}{H_{\text{Asian}, i} - L_{\text{Asian}, i}}$$
- **Ex-Post Classification**: Post-breakout MFE, MAE, and PBER are strictly classified as **EX-POST DESCRIPTIVE METRICS**. They describe event evolution AFTER the breakout; they must NEVER be interpreted as predictive signals available at $t_{\text{break}}$.
- **Incomplete Horizon Handling**: If the 2-hour window crosses a dataset boundary or weekend gap, PBER is marked `UNAVAILABLE` (`None`) and excluded.

#### 5. Overlapping Window & Censoring Rule
If a London breakout occurs late in the session (e.g. at 15:00 UTC, 1 hour before NY session start at 16:00 UTC), its 2-hour window ($15:00 \dots 17:00 \text{ UTC}$) is censored at 16:00 UTC if New York experiences a separate breakout event at $\ge 16:00 \text{ UTC}$. This prevents a single price path from being counted twice across overlapping events.

#### 6. Statistical Unit & Pairing for H5
- **Day-Paired Structure**: On trading days where **BOTH** London and New York experience a qualifying breakout, the follow-through metrics form a paired daily difference:
  $$\Delta \text{PBER}_i = \text{PBER}_{\text{London}, i} - \text{PBER}_{\text{NY}, i}$$
- **Primary Statistical Test**: **Paired Wilcoxon Signed-Rank Test** on paired daily differences $\Delta \text{PBER}_i$.
- **Unpaired Secondary Check**: For days where only one session experiences a breakout, an unpaired Mann-Whitney U test is reported as a secondary check.
- **Missing Event Rule**: Missing breakout sessions are NOT converted to zero. Days with no breakouts in both sessions are excluded from paired analysis without zero substitution.

#### 7. Independence from Breakout Frequency
H4 evaluates **Breakout Frequency** ($P(\text{Breakout})$). H5 evaluates **Follow-Through conditional on a breakout occurring** ($\text{PBER} \mid \text{Breakout}$). H5 results describe post-breakout price behavior and do NOT imply overall session breakout probability.

---

## 6. Block-Preserving Bootstrapping Method

When calculating 95% Confidence Intervals for effect sizes, bootstrapping MUST preserve intra-day dependence.

- **Resampling Unit**: **TRADING DAY** ($D_i$). Entire trading days $D_i$ (containing Asian, London, and NY session triplets) are resampled with replacement (2,000 $\text{BCa}$ bootstrap iterations).
- **Prohibition**: Individual session observations are NEVER resampled independently.

---

## 7. Multiple Testing Strategy (3 Testing Families)

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                         FAMILY A: CONFIRMATORY TESTING                      │
│  - Scope: 14 Datasets x 5 Primary Hypotheses = 70 Primary Experiment Units   │
│  - H5 Placement: Single Pre-Specified London-vs-NY 2h PBER Primary Test      │
│  - Control Method: Holm-Bonferroni Family-Wise Error Rate (FWER)            │
│  - Target Family Alpha: alpha_family = 0.01                                 │
└─────────────────────────────────────────────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          FAMILY B: SECONDARY TRANSITIONS                    │
│  - Scope: 14 Datasets x 3 Transition Pairs = 42 Secondary Experiment Units  │
│  - Control Method: Benjamini-Hochberg False Discovery Rate (FDR)            │
│  - Target FDR Threshold: q* = 0.05                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          FAMILY C: EXPLORATORY & ROBUSTNESS                 │
│  - Scope: Multi-horizon (1h, 4h) PBER checks, Volatility Regime, Sub-period. │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. Robustness Analysis Plan (4 Structural Dimensions)

1. **Symbol Generalization**: `XAUUSD`, `EURUSD`, `GBPUSD`, `USDJPY`.
2. **Timeframe Scale Stability**: 1M, 5M, 15M, 1H, 4H.
3. **Sub-Period Half-Split**: 2024 H1 vs 2025 H2. Effect size must preserve sign and remain within $\pm 25\%$ magnitude.
4. **Volatility Regime Stability**: Top 33% ATR vs Bottom 33% ATR days.

---

## 9. Resource Estimates & Operating Envelope

- **Host Hardware**: Intel i3-1115G4 (2 Cores / 4 Logical Processors), 8 GB RAM, Python 3.12.13.
- **Max Worker Concurrency**: **2 worker threads** (Strictly enforced host preservation).
- **Pre-Execution Runtime Estimate**: **~ 2.8 minutes** (Unmeasured pre-execution estimate).
- **Peak RAM Usage**: **~ 1.6 GB**.
- **Storage Footprint**: **~ 35 MB**.

---

## 10. Decision Framework

| Decision Category | Scientific Criteria |
|---|---|
| **STRONG EVIDENCE** | $p < 0.01$ (Holm-Bonferroni FWER), Medium Effect Size ($\eta^2 \ge 0.06$ / Kendall's $W \ge 0.15$), 95% CI excludes 0, passes 3+ Robustness Gates. |
| **MODERATE EVIDENCE** | $p < 0.01$, Small/Medium Effect Size, passes 2 Robustness Gates. |
| **WEAK / EXPLORATORY** | $p < 0.05$, Small Effect Size, or fails sub-period stability check. |
| **NO EVIDENCE** | $p \ge 0.05$ (Failure to reject null hypothesis). |
| **CONTRADICTED** | Statistically significant effect in opposite direction to hypothesis. |
| **NON-ROBUST** | Statistically significant overall, but effect flips sign across sub-periods. |

---

## 11. Final Pre-Execution Checklist

| # | Checklist Verification Item | Status |
|:---:|---|:---:|
| **1** | Is Asian range complete (08:00 UTC) before breakout detection? | **YES** |
| **2** | Is Asian session excluded from breaking its own incomplete range? | **YES** |
| **3** | Are London and New York the explicit eligible sessions for H5? | **YES** |
| **4** | Is the 1-event-per-session/day rule deterministic? | **YES** |
| **5** | Is H5 follow-through strictly conditional on an actual breakout? | **YES** |
| **6** | Are MFE, MAE, and PBER classified as ex-post descriptive metrics only? | **YES** |
| **7** | Is trading-day pairing preserved for H5 (Paired Wilcoxon Signed-Rank)? | **YES** |
| **8** | Are missing breakout events excluded without zero substitution? | **YES** |
| **9** | Are overlapping post-breakout windows explicitly censored at session start? | **YES** |
| **10** | Do H4 (frequency) and H5 (follow-through) answer different questions? | **YES** |
| **11** | Is multiple testing treatment for H5 explicit in Family A? | **YES** |
| **12** | Can another researcher reproduce the exact R001 design from this spec? | **YES** |

---

## 12. Summary & Governance Compliance

- **Source Code Modified**: **NONE (0 files)**
- **Tests Modified**: **NONE (0 files)**
- **Datasets Modified**: **NONE (0 files)**
- **Configuration Modified**: **NONE (0 files)**
- **Specification File Updated**: `docs/research/R001_MARKET_SESSION_STRUCTURE.md`
- **Git Commit Executed**: **NONE (0 commits executed)**
