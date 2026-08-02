# ATHENA v2 — Quantitative Research Methodology

**Document Version:** v2.0.0  
**Status:** Approved Research Framework  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document defines the formal scientific research methodology for **ATHENA v2**.

It specifies the end-to-end scientific lifecycle required to discover, formulate, test, validate, and document quantitative financial hypotheses. The methodology establishes strict mathematical safeguards to eliminate p-hacking, selection bias, and backtest overfitting, ensuring that all findings represent genuine statistical anomalies rather than random noise.

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [The Scientific Lifecycle Overview](#3-the-scientific-lifecycle-overview)
4. [Hypothesis Formulation ($H_0$ vs $H_1$)](#4-hypothesis-formulation-h_0-vs-h_1)
5. [Data Selection & Lineage Protocols](#5-data-selection--lineage-protocols)
6. [Feature Engineering & Stationarity](#6-feature-engineering--stationarity)
7. [Simulation & Validation Framework](#7-simulation--validation-framework)
8. [Statistical Significance & Overfitting Testing](#8-statistical-significance--overfitting-testing)
   * [8.1 Probabilistic Sharpe Ratio (PSR)](#81-probabilistic-sharpe-ratio-psr)
   * [8.2 Deflated Sharpe Ratio (DSR)](#82-deflated-sharpe-ratio-dsr)
   * [8.3 Family-Wise Error Rate (FWER) & False Discovery Rate (FDR) Controls](#83-family-wise-error-rate-fwer--false-discovery-rate-fdr-controls)
   * [8.4 White's Reality Check & Hansen's Superior Predictive Ability](#84-whites-reality-check--hansens-superior-predictive-ability)
9. [Documentation & Research Artifact Logging](#9-documentation--research-artifact-logging)
10. [Knowledge Base Management](#10-knowledge-base-management)
11. [Cross References](#11-cross-references)
12. [Revision History](#12-revision-history)
13. [Future Improvements](#13-future-improvements)

---

## 3. The Scientific Lifecycle Overview

Every quantitative investigation within ATHENA v2 must follow seven sequential stages:

```text
[ 1. Hypothesis Formulation ] ---> [ 2. Data Selection & Lineage ]
                                                |
                                                v
[ 4. Validation & Cross-Val ]  <--- [ 3. Feature Engineering ]
              |
              v
[ 5. Statistical Rigor (DSR/PSR) ] ---> [ 6. Documentation & Log ]
                                                |
                                                v
                                  [ 7. Knowledge Base Update ]
```

---

## 4. Hypothesis Formulation ($H_0$ vs $H_1$)

Every research task must begin with an explicit mathematical hypothesis recorded in an Experiment Catalog entry ([08_Experiment_Catalog.md](08_Experiment_Catalog.md)) **BEFORE** running backtests or feature extraction.

* **Null Hypothesis ($H_0$)**: The proposed feature or signal exhibits zero predictive capability over asset returns beyond standard risk factor exposures (e.g., expected excess return $\mu = 0$, or Sharpe Ratio $SR \le SR_0$).
* **Alternative Hypothesis ($H_1$)**: The proposed feature exhibits statistically significant predictive power ($\mu > 0$, $SR > SR_0$) after adjusting for transaction costs and multiple trial attempts.
* **Pre-Registration Requirement**: The researcher must pre-register target asset classes, timeframe granularities, parameter search spaces, and total number of trial iterations.

---

## 5. Data Selection & Lineage Protocols

* **Source Integrity**: Data must be loaded via the Data Layer interfaces specified in [07_API_Reference.md](07_API_Reference.md). Direct manual modification of data files is forbidden.
* **Lineage Tagging**: Every dataset slice must append metadata capturing raw dataset hash, cleaning parameter version, and timestamp boundaries.
* **In-Sample / Out-Of-Sample Splitting**:
  * **In-Sample (IS)**: Maximum 60% of temporal range for feature exploration and parameter calibration.
  * **Out-Of-Sample (OOS)**: Minimum 40% reserved strictly for final single-pass validation.
  * **Embargoing**: Explicit temporal buffer (e.g., 5 days or 1% of time range) between IS and OOS segments to eliminate serial correlation leakage.

---

## 6. Feature Engineering & Stationarity

* **Zero Look-Ahead Guarantee**: Features computed at time $t$ must strictly use data $x_\tau$ where $\tau \le t$.
* **Stationarity Testing**: Raw time-series must be evaluated for stationarity using Augmented Dickey-Fuller (ADF) and Kwiatkowski-Phillips-Schmidt-Shin (KPSS) tests. Non-stationary series must be transformed via fractional differentiation or log-return transformations.
* **Scaling & Normalization**: Normalization parameters (mean, standard deviation, min/max) must be calculated exclusively on In-Sample training splits and applied deterministically to Out-Of-Sample splits.

---

## 7. Simulation & Validation Framework

* **Event-Loop & Vector Simulation**: Backtest execution simulates market friction drag via `SimulationEngine`, including:
  * Linear and non-linear drag models (`LinearDragModel`).
  * Tiered exchange fee and slippage structures.
  * Portfolio position and trade table calculations.
* **Walk-Forward Validation Engine (`WalkForwardValidator`)**:
  * Evaluates out-of-sample temporal robustness across sliding windows.
  * Supports three window modes: **Rolling Window** (fixed-length train/test), **Anchored Window** (expanding train, fixed test), and **Expanding Window** (growing evaluation train).
* **Combinatorial Purged Cross-Validation (`CPCVValidator`)**:
  * Replaces standard k-fold cross-validation using `CPCVSplitter` with temporal purging and embargoing.
  * Generates $\binom{N}{k}$ combinatorial paths to evaluate Sharpe Ratio distribution stability across out-of-sample sub-periods.
* **Monte Carlo Resampling Engine (`MonteCarloValidator`)**:
  * Resamples execution sequences using three distinct methods: **Trade Order Shuffle**, **Bootstrap Resampling**, and **Stationary Bootstrap**.
  * Evaluates metric distributions, median Sharpe, and probability of ruin under non-iid execution sequences.
* **Research Report Enhancement Engine (`ResearchReportEngine`)**:
  * Generates institutional research tearsheets comprising Executive Summary, Performance Metrics (CAGR, Sortino, Calmar, Expectancy, Profit Factor, Exposure), Statistical Validation (PSR, DSR, p-value), Risk Analysis (VaR 95%, CVaR 95%, Skewness, Kurtosis), and 6 vector SVG charts (Equity Curve, Drawdown, Monthly Heatmap, Return Distribution, Trade Duration, Rolling Sharpe).

---

## 8. Statistical Significance & Overfitting Testing

### 8.1 Probabilistic Sharpe Ratio (PSR)
PSR evaluates the probability that an estimated Sharpe Ratio $\hat{SR}$ exceeds a benchmark $SR^*$, given non-normal returns with skewness $\gamma_3$ and kurtosis $\gamma_4$:

$$\text{PSR}(SR^*) = Z \left( \frac{(\hat{SR} - SR^*) \sqrt{T - 1}}{\sqrt{1 - \gamma_3 \hat{SR} + \frac{\gamma_4 - 1}{4} \hat{SR}^2}} \right)$$

Minimum acceptable threshold: **PSR > 0.95 (95% confidence)**.

### 8.2 Deflated Sharpe Ratio (DSR)
DSR corrects PSR for multiple testing (p-hacking) across $N$ trial iterations and variable backtest lengths:

$$SR^* = \sqrt{\text{V}} \left( (1 - \gamma) Z^{-1} \left( 1 - \frac{1}{N} \right) + \gamma Z^{-1} \left( 1 - \frac{1}{N e} \right) \right)$$

where $\text{V}$ is the variance of Sharpe Ratios across $N$ trials. Minimum acceptable threshold: **DSR > 0.95**.

### 8.3 Family-Wise Error Rate (FWER) & False Discovery Rate (FDR) Controls
When testing $N$ simultaneous features, apply **Bonferroni-Holm** (FWER control) or **Benjamini-Hochberg** (FDR control) adjustments to adjusted p-values.

### 8.4 White's Reality Check & Hansen's Superior Predictive Ability
All strategy models derived from multi-parameter sweeps must pass White's Reality Check via bootstrap resampling to confirm performance superiority over a benchmark index is not due to lucky data draw.

---

## 9. Documentation & Research Artifact Logging

Every research run automatically produces an immutable Research Artifact containing:
1. Complete YAML configuration file.
2. Random seeds used.
3. Feature matrix checksums.
4. Full statistical metrics table (IS/OOS Sharpe Ratios, PSR, DSR, Maximum Drawdown, Turnover).
5. Diagnostic plots (cumulative return curves, rolling drawdown, feature importance scores).

Artifacts are archived in the repository's research database via the Storage Layer ([07_API_Reference.md](07_API_Reference.md)).

---

## 10. Knowledge Base Management

ATHENA v2 maintains an active Knowledge Base of all completed experiments:
* **Negative Results Are First-Class Findings**: Experiments yielding rejected null hypotheses ($H_0$ accepted) MUST be documented in full to prevent future researchers from re-testing failed ideas.
* **Searchable Experiment Index**: Every experiment is indexed in `08_Experiment_Catalog.md` with tags for asset class, feature category, and outcome.

---

## 11. Cross References

* [01_Constitution.md](01_Constitution.md) — Fundamental tenets governing scientific rigor.
* [02_Architecture.md](02_Architecture.md) — System architecture supporting the research lifecycle.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Technical requirements for validation algorithms.
* [07_API_Reference.md](07_API_Reference.md) — Interface documentation for `ValidationEngine`.
* [08_Experiment_Catalog.md](08_Experiment_Catalog.md) — Standardized templates for experiment logging.
* [09_QA_Handbook.md](09_QA_Handbook.md) — Statistical testing protocols in QA regression suites.

---

## 12. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial release of scientific research methodology for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization for Walk-Forward, CPCV, Monte Carlo, & Reporting Engine. |

---

## 13. Future Improvements

1. Incorporate automated Bayesian parameter estimation and Markov Chain Monte Carlo (MCMC) feature uncertainty bounds.
2. Implement automated clustering of feature correlation trees to eliminate redundant quantitative signals.
