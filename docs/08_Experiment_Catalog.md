# ATHENA v2 — Quantitative Experiment Catalog

**Document Version:** v2.0.0  
**Status:** Approved Research Standard  
**Classification:** Institutional Technical Specification  

---

## 1. Purpose

This document provides standardized, institutionally rigorous research experiment templates for **ATHENA v2**.

To maintain scientific integrity and prevent selective reporting, all quantitative research investigations across six primary domains (Session, Correlation, Trend, Liquidity, Volatility, and Machine Learning) MUST utilize these standardized templates. Every experiment follows the exact scientific lifecycle mandated in [04_Research_Methodology.md](04_Research_Methodology.md).

---

## 2. Table of Contents

1. [Purpose](#1-purpose)
2. [Table of Contents](#2-table-of-contents)
3. [Standard Experiment Template Schema](#3-standard-experiment-template-schema)
4. [Template 1: Session Research](#4-template-1-session-research)
5. [Template 2: Correlation Research](#5-template-2-correlation-research)
6. [Template 3: Trend Research](#6-template-3-trend-research)
7. [Template 4: Liquidity Research](#7-template-4-liquidity-research)
8. [Template 5: Volatility Research](#8-template-5-volatility-research)
9. [Template 6: Machine Learning Research](#9-template-6-machine-learning-research)
10. [Cross References](#10-cross-references)
11. [Revision History](#11-revision-history)
12. [Future Improvements](#12-future-improvements)

---

## 3. Standard Experiment Template Schema

Every experiment record in the catalog must specify the following 8 structural sections:

1. **Header Metadata**: Experiment ID, Title, Researcher, Date, Target Assets.
2. **Hypothesis Formulation**: Formal statement of $H_0$ (Null) and $H_1$ (Alternative).
3. **Dataset & Granularity**: Source files, time range, bar/tick timeframe, cleaning parameters.
4. **Feature Specification**: List of features, lookback parameters, mathematical formulas.
5. **Baseline Comparison**: Benchmark strategy or buy-and-hold reference.
6. **Execution Protocol**: Parameter search space, drag models, IS/OOS split ranges.
7. **Statistical Testing Protocol**: PSR, DSR, FWER adjustments, minimum threshold gates.
8. **Findings & Knowledge Base Entry**: Conclusion, rejection decision, archived artifact hash.

---

## 4. Template 1: Session Research

```text
===================================================================================
EXPERIMENT ID: EXP-SES-YYYYMMDD-01
TITLE: Intraday Session Overlap Volatility Premium
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: EUR-USD, GBP-USD (1-minute OHLCV)
===================================================================================

1. HYPOTHESIS FORMULATION
   - Null Hypothesis (H0): Asset returns during London/New York session overlap 
     exhibit zero risk premium difference compared to single-session baseline (SR_overlap <= SR_base).
   - Alternative Hypothesis (H1): Session overlap liquidity transitions yield statistically 
     significant directional momentum alpha (SR_overlap > SR_base).

2. DATASET & GRANULARITY
   - Source: data/cleaned/fx_1m_2020_2025.parquet
   - Range: 2020-01-01 to 2025-12-31 UTC
   - Split: In-Sample (2020-2023), Out-Of-Sample (2024-2025). Embargo: 5 days.

3. FEATURE SPECIFICATION
   - Feature 1: session_enum (0: Asian, 1: London, 2: NY, 3: London/NY Overlap)
   - Feature 2: session_volume_zscore (Rolling 20-day mean/std of volume during overlap)

4. BASELINE COMPARISON
   - Baseline: Passive 24-hour buy-and-hold of underlying FX pair.

5. EXECUTION PROTOCOL
   - Strategy: Long/Short allocation conditioned on session_enum == 3 and volume_zscore > 1.5.
   - Drag Model: Linear slippage 0.2 pips, fee 0.1 pips.

6. STATISTICAL TESTING PROTOCOL
   - Benchmark Sharpe (SR*): 0.0
   - Confidence Gate: PSR > 0.95, DSR > 0.95 (adjusted for N=12 trial iterations).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 (RETAIN H0) ]
   - Observed DSR: [ Value ] | Observed PSR: [ Value ]
   - Artifact Hash: SHA256-[ 64-character hex string ]
===================================================================================
```

---

## 5. Template 2: Correlation Research

```text
===================================================================================
EXPERIMENT ID: EXP-COR-YYYYMMDD-01
TITLE: Cross-Asset Lead-Lag Fractional Correlation
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: BTC-USDT, ETH-USDT (5-minute bars)
===================================================================================

1. HYPOTHESIS FORMULATION
   - H0: Rolling fractionally differenced correlation between BTC and ETH leads 
     yields zero predictive power for ETH 15-minute forward returns.
   - H1: High rolling cross-correlation divergence predicts short-term mean reversion returns.

2. DATASET & GRANULARITY
   - Source: data/cleaned/crypto_5m_2021_2025.parquet
   - Timeframe: 5-minute bars | Range: 2021-01-01 to 2025-12-31 UTC

3. FEATURE SPECIFICATION
   - Feature 1: frac_diff_btc (d=0.35)
   - Feature 2: frac_diff_eth (d=0.35)
   - Feature 3: rolling_cross_corr_60m (Pearson correlation over 12-bar window)

4. BASELINE COMPARISON
   - Baseline: Equal-weighted BTC/ETH buy-and-hold portfolio.

5. EXECUTION PROTOCOL
   - Strategy: Rebalance portfolio weights proportional to correlation residual divergence.
   - Drag Model: Tiered taker fee 0.05%, square-root market impact slippage.

6. STATISTICAL TESTING PROTOCOL
   - Confidence Gate: DSR > 0.95 (adjusted for N=40 trial iterations).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 (RETAIN H0) ]
   - Observed DSR: [ Value ] | Artifact Hash: SHA256-[ Hex ]
===================================================================================
```

---

## 6. Template 3: Trend Research

```text
===================================================================================
EXPERIMENT ID: EXP-TRD-YYYYMMDD-01
TITLE: Adaptive Fractional Difference Trend Filter
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: SPY, QQQ (1-hour bars)
===================================================================================

1. HYPOTHESIS FORMULATION
   - H0: Memory-preserving fractionally differenced series yields no higher Sharpe Ratio 
     than standard moving average crossover (SR_frac <= SR_sma).
   - H1: Fractionally differenced trend signals eliminate lag while retaining stationarity, 
     achieving SR_frac > SR_sma.

2. DATASET & GRANULARITY
   - Source: data/cleaned/equities_1h_2015_2025.parquet

3. FEATURE SPECIFICATION
   - Feature 1: frac_diff_close (Optimal d evaluated via ADF stationary test p < 0.01)
   - Feature 2: rolling_zscore_frac (200-bar rolling normalization)

4. BASELINE COMPARISON
   - Baseline: 50/200 Simple Moving Average Crossover Strategy.

5. EXECUTION PROTOCOL
   - Strategy: Position allocation = sign(rolling_zscore_frac) * clip(abs(zscore), 0, 1).
   - Drag Model: Fee 0.001 $/share, linear slippage 0.01%.

6. STATISTICAL TESTING PROTOCOL
   - Gate: PSR > 0.95, DSR > 0.95 (N=25 search iterations).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 ]
   - Observed DSR: [ Value ] | Artifact Hash: SHA256-[ Hex ]
===================================================================================
```

---

## 7. Template 4: Liquidity Research

```text
===================================================================================
EXPERIMENT ID: EXP-LIQ-YYYYMMDD-01
TITLE: Order Book Imbalance & Liquidity Vacuum Reversal
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: BTC-USDT (Tick / Order Depth)
===================================================================================

1. HYPOTHESIS FORMULATION
   - H0: Top-5 bid/ask depth imbalance ratio holds zero predictive power for 
     sub-minute price impact.
   - H1: Order book depth imbalance > 3.0 accurately predicts immediate 10-tick price direction.

2. DATASET & GRANULARITY
   - Source: data/cleaned/orderbook_depth_ticks_2025.parquet

3. FEATURE SPECIFICATION
   - Feature 1: bid_ask_imbalance_ratio (sum(bid_vol_5) / sum(ask_vol_5))
   - Feature 2: spread_widening_speed (derivative of top bid/ask spread)

4. BASELINE COMPARISON
   - Baseline: Random direction trade entry under identical drag.

5. EXECUTION PROTOCOL
   - Strategy: High-frequency signal entry with strict 15-second time stop.
   - Drag Model: Explicit taker fee 0.04%, order book walk execution simulation.

6. STATISTICAL TESTING PROTOCOL
   - Gate: DSR > 0.98 (High-frequency regime requires 98% confidence).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 ]
   - Observed DSR: [ Value ] | Artifact Hash: SHA256-[ Hex ]
===================================================================================
```

---

## 8. Template 5: Volatility Research

```text
===================================================================================
EXPERIMENT ID: EXP-VOL-YYYYMMDD-01
TITLE: Parkinson Volatility Ratio & Regime Shift
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: ETH-USDT (15-minute bars)
===================================================================================

1. HYPOTHESIS FORMULATION
   - H0: Ratio of Parkinson extreme-value volatility to Garman-Klass volatility 
     provides no directional volatility expansion signal.
   - H1: Volatility ratio spikes > 2.0 precede explosive volatility expansion breakouts.

2. DATASET & GRANULARITY
   - Source: data/cleaned/crypto_15m_2022_2025.parquet

3. FEATURE SPECIFICATION
   - Feature 1: parkinson_vol (14-period extreme value estimator)
   - Feature 2: garman_klass_vol (14-period open-high-low-close estimator)
   - Feature 3: vol_ratio (parkinson_vol / garman_klass_vol)

4. BASELINE COMPARISON
   - Baseline: Standard ATR (Average True Range) volatility breakout model.

5. EXECUTION PROTOCOL
   - Strategy: Volatility breakout entry when vol_ratio > threshold; position sizing 
     inversely proportional to Garman-Klass vol.

6. STATISTICAL TESTING PROTOCOL
   - Gate: PSR > 0.95, DSR > 0.95 (N=30 iterations).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 ]
   - Observed DSR: [ Value ] | Artifact Hash: SHA256-[ Hex ]
===================================================================================
```

---

## 9. Template 6: Machine Learning Research

```text
===================================================================================
EXPERIMENT ID: EXP-ML-YYYYMMDD-01
TITLE: Purged XGBoost Directional Classifier on Stationarized Features
RESEARCHER: [Quantitative Researcher Name]
TARGET ASSETS: SPY, QQQ, IWM (5-minute bars)
===================================================================================

1. HYPOTHESIS FORMULATION
   - H0: XGBoost classifier trained on fractionally differenced features achieves Out-Of-Sample 
     ROC-AUC <= 0.50 (no better than random guessing).
   - H1: Purged cross-validated XGBoost model achieves OOS ROC-AUC >= 0.56, producing 
     statistically significant positive risk-adjusted returns after transaction drag.

2. DATASET & GRANULARITY
   - Source: data/cleaned/etf_5m_2018_2025.parquet
   - Cross-Validation: 5-fold Combinatorial Purged Cross-Validation (CPCV) with 10-bar embargo.

3. FEATURE SPECIFICATION
   - Features: 35 stationary technical/volume features (frac_diff, rolling_rsi, 
     volatility_ratios, cross_asset_spreads). All normalized via IS z-score.

4. BASELINE COMPARISON
   - Baseline: Logistic Regression classifier trained on identical features.

5. EXECUTION PROTOCOL
   - Model: XGBoost Classifier (max_depth=4, learning_rate=0.01, n_estimators=300).
   - Signal: Allocation = Predicted Probability - 0.50.
   - Drag Model: Fee 0.0005 $/share, square-root market impact.

6. STATISTICAL TESTING PROTOCOL
   - Gate: OOS ROC-AUC > 0.55 (p < 0.01), DSR > 0.95 (adjusted for N=100 hyperparameter trials).

7. FINDINGS & KNOWLEDGE BASE LOG
   - Decision: [ ACCEPT H1 / REJECT H1 ]
   - Observed OOS ROC-AUC: [ Value ] | Observed DSR: [ Value ]
   - Artifact Hash: SHA256-[ Hex ]
===================================================================================
```

---

## 10. Cross References

* [01_Constitution.md](01_Constitution.md) — System tenets governing hypothesis verification.
* [04_Research_Methodology.md](04_Research_Methodology.md) — Scientific methodology underlying templates.
* [05_Technical_Requirements.md](05_Technical_Requirements.md) — Data schemas for experiment features.
* [07_API_Reference.md](07_API_Reference.md) — API interfaces executing catalog experiments.
* [09_QA_Handbook.md](09_QA_Handbook.md) — Regression verification of catalog findings.

---

## 11. Revision History

| Version | Date | Author | Description of Changes |
| :--- | :--- | :--- | :--- |
| **v2.0.0** | 2026-07-31 | Lead Architect & Technical Writer | Initial release of standardized experiment catalog templates for ATHENA v2. |
| **v2.1.0** | 2026-08-02 | Lead Architect & Technical Writer | Milestone M3 Documentation Synchronization for experiment templates and research artifacts. |

---

## 12. Future Improvements

1. Automate template CLI generator (`athena-research catalog new --template ml`).
2. Add Deep Learning (Transformer / Temporal Fusion Transformer) experiment template.
