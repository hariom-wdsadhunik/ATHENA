# Chapter 9: Statistical Validation & Overfitting Prevention

## 1. Purpose

### Problem Solved
Traditional backtest validation (e.g. 70% in-sample / 30% out-of-sample split) is vulnerable to overfitting and data leakage due to serial correlation and overlapping holding periods. 

ATHENA's **Statistical Validation Engine** (`src/athena/validation/`) implements advanced quantitative methods—**Combinatorial Purged Cross-Validation (CPCV)**, **Walk-Forward Analysis**, **Deflated Sharpe Ratio (DSR)**, **Probabilistic Sharpe Ratio (PSR)**, and **Probability of Backtest Overfitting (PBO)**—to prevent overfitting.

---

## 2. Architecture & Subsystem Modules

```
src/athena/validation/
├── __init__.py          # Validation engine exports
├── cpcv.py              # Combinatorial Purged Cross-Validation (CPCV)
├── walk_forward.py      # Anchored & Rolling Walk-Forward Validator
├── statistical.py       # DSR, PSR, and Skewness/Kurtosis metrics
├── monte_carlo.py       # Stationary & trade shuffle Monte Carlo resampler
└── pbo.py               # Probability of Backtest Overfitting estimator
```

---

## 3. Combinatorial Purged Cross-Validation (CPCV) (`src/athena/validation/cpcv.py`)

CPCV partitions $N$ observation groups into $N \choose k$ combinatorial splits. To prevent data leakage across temporal boundaries, it applies:
1. **Purging**: Removes training samples whose evaluation windows overlap with testing samples.
2. **Embargoing**: Removes training samples immediately following test sets to eliminate serial correlation leakage.

$$\text{Number of Combinatorial Paths} = \phi = \frac{k}{N} \binom{N}{k}$$

```python
class CPCVValidator:
    """Combinatorial Purged Cross-Validation Engine."""
    
    def evaluate(self, table: pa.Table, strategy: BaseStrategy, n_splits: int = 6, k_test: int = 2) -> CPCVResult:
        # 1. Generate combinatorial group splits
        # 2. Apply purging and embargoing boundaries
        # 3. Execute strategy simulation on test paths
        # 4. Compute path Sharpe distribution & DSR
```

---

## 4. Deflated Sharpe Ratio (DSR) & Probabilistic Sharpe Ratio (PSR) (`src/athena/validation/statistical.py`)

### Probabilistic Sharpe Ratio (PSR)
Calculates the probability that the estimated Sharpe Ratio $\hat{SR}$ exceeds a benchmark threshold $SR^*$, adjusting for non-normal return distributions (skewness $\gamma_3$ and kurtosis $\gamma_4$):

$$\text{PSR}(SR^*) = Z\left( \frac{(\hat{SR} - SR^*) \sqrt{T-1}}{\sqrt{1 - \gamma_3 \hat{SR} + \frac{\gamma_4 - 1}{4} \hat{SR}^2}} \right)$$

### Deflated Sharpe Ratio (DSR)
Adjusts PSR for multiple testing over $N$ strategy trials:

$$SR^* = \sqrt{\text{Var}(\hat{SR})} \left( (1 - \gamma) Z^{-1}\left(1 - \frac{1}{N}\right) + \gamma Z^{-1}\left(1 - \frac{1}{N e}\right) \right)$$

---

## 5. Walk-Forward Analysis (`src/athena/validation/walk_forward.py`)

Supports both **Rolling Window** and **Anchored Expanding Window** out-of-sample evaluation:
```
Rolling Walk-Forward:
[ Train 1 ] [ Test 1 ]
            [ Train 2 ] [ Test 2 ]
                        [ Train 3 ] [ Test 3 ]

Anchored Walk-Forward:
[ Train 1       ] [ Test 1 ]
[ Train 1 + 2          ] [ Test 2 ]
[ Train 1 + 2 + 3             ] [ Test 3 ]
```

---

## 6. Sequence Diagram: CPCV Validation Execution Flow

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant CPCV as CPCVValidator
    participant Stat as StatisticalMetrics
    participant Sim as SimulationEngine

    Orch->>CPCV: evaluate(table, strategy, n_splits=6, k_test=2)
    CPCV->>CPCV: Generate C(6, 2) = 15 Combinatorial Folds
    CPCV->>CPCV: Apply Purging & Embargo Boundaries
    loop For each Combinatorial Fold
        CPCV->>Sim: run(test_fold_table, strategy_signals)
        Sim-->>CPCV: Fold Sharpe & Return Curve
    end
    CPCV->>Stat: calculate_dsr(fold_sharpes, n_trials=100)
    Stat-->>CPCV: DSR Score (0.94) & PBO (0.04)
    CPCV-->>Orch: ValidationScore object
```

---

## 7. Knowledge Check (10 Questions)

1. What are the two boundary isolation mechanisms used in CPCV?
2. What is the formula for the Probabilistic Sharpe Ratio (PSR)?
3. How does Deflated Sharpe Ratio (DSR) adjust for multiple testing?
4. What is the difference between Rolling and Anchored Walk-Forward validation?
5. What does a Probability of Backtest Overfitting (PBO) score $> 0.50$ indicate?
6. Why are unpurged cross-validation splits dangerous in time-series analysis?
7. What method generates synthetic return paths via stationary block resampling?
8. What parameters are required by `CPCVValidator.evaluate()`?
9. How does purging eliminate data leakage?
10. What threshold of PSR is typically required for strategy acceptance?

---

## 8. Practical Exercises

### Exercise 9.1: Run Statistical Validation Tests
Run `python -m pytest tests/unit/test_validation.py` to verify CPCV purging math, DSR calculations, and Walk-Forward temporal isolation.
