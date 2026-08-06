# Chapter 6: Feature Engineering Pipeline & Audit

## 1. Purpose

### Problem Solved
In quantitative trading research, feature engineering (calculating indicators, volatilities, and stationary price transformations) is the most common entry point for **data leakage and lookahead bias**. For example:
- Standardizing a time-series using global mean and standard deviation computed over both historical and future periods.
- Centered rolling windows ($t-N \dots t+N$) using future price bars.
- Fractional differentiation using non-causal filters.

The **Feature Engineering Framework** (`src/athena/features/`) provides a modular, vectorized transformer architecture with mandatory **zero-leakage audit gates**.

---

## 2. Architecture & File Structure

```
src/athena/features/
├── __init__.py          # Transformer exports
├── base.py              # FeatureTransformer abstract base class
├── transformers.py      # RSI, ATR, Rolling Volatility, FracDiff implementations
├── pipeline.py          # FeaturePipeline orchestrator & chain execution
├── vectorized.py        # High-throughput NumPy/PyArrow kernel algorithms
└── audit.py             # Zero-leakage audit gate & temporal causality checker
```

---

## 3. Base Transformer Abstraction (`src/athena/features/base.py`)

```python
from abc import ABC, abstractmethod
import pyarrow as pa

class FeatureTransformer(ABC):
    """Abstract base class for all causal feature transformers."""
    
    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def transform(self, table: pa.Table) -> pa.Table:
        """Applies vectorized feature transformation to PyArrow Table.
        
        Must return a new PyArrow Table augmented with the new feature column.
        Must NOT mutate the input table or modify past history based on future data.
        """
    
    @abstractmethod
    def get_feature_names(self) -> list[str]:
        """Returns list of feature column names produced by this transformer."""
```

---

## 4. Key Feature Transformers (`src/athena/features/transformers.py`)

1. **`RSIFeatureTransformer`**: Vectorized Relative Strength Index calculation over window $N$ (default $14$):
   $$\text{RS} = \frac{\text{EMA}(\text{Gain}, N)}{\text{EMA}(\text{Loss}, N)}, \quad \text{RSI} = 100 - \frac{100}{1 + \text{RS}}$$
2. **`ATRFeatureTransformer`**: Average True Range indicator over window $N$ (default $14$):
   $$\text{TR}_t = \max\left(\text{High}_t - \text{Low}_t, \, |\text{High}_t - \text{Close}_{t-1}|, \, |\text{Low}_t - \text{Close}_{t-1}|\right)$$
3. **`RollingVolatilityTransformer`**: Rolling annualised standard deviation of log returns over window $N$ (default $20$):
   $$\sigma_{\text{ann}} = \text{std}(\ln(P_t / P_{t-1})) \times \sqrt{252 \times 288}$$
4. **`FractionalDifferentiationTransformer`**: Memory-preserving stationary price transformation using binomial expansion weights:
   $$(1-B)^d X_t = \sum_{k=0}^{\infty} w_k X_{t-k}, \quad w_k = -w_{k-1} \frac{d - k + 1}{k}$$

---

## 5. Zero-Leakage Audit Gate (`src/athena/features/audit.py`)

The `ZeroLeakageAudit` engine verifies that a transformer's output at bar $t$ is strictly invariant to modifications in price data at bars $t+k$ ($k > 0$).

```python
def audit_zero_leakage(transformer: FeatureTransformer, table: pa.Table, cutoff_idx: int = 100) -> bool:
    """Verifies that truncating or mutating future rows does not alter historical feature outputs."""
    # 1. Transform full table
    full_output = transformer.transform(table)
    
    # 2. Mutate future rows past cutoff_idx
    mutated_table = mutate_future_rows(table, cutoff_idx)
    mutated_output = transformer.transform(mutated_table)
    
    # 3. Assert historical values [0 : cutoff_idx] match exactly
    return check_exact_match(full_output[:cutoff_idx], mutated_output[:cutoff_idx])
```

---

## 6. Sequence Diagram: Feature Pipeline Execution

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant Pipe as FeaturePipeline
    participant Audit as ZeroLeakageAudit
    participant RSI as RSIFeatureTransformer
    participant Frac as FracDiffTransformer

    Orch->>Pipe: transform(table, config)
    Pipe->>Audit: audit_pipeline(transformers, table)
    Audit-->>Pipe: Audit Passed (0 Leakage)
    Pipe->>RSI: transform(table)
    RSI-->>Pipe: Table + "rsi_14"
    Pipe->>Frac: transform(table_with_rsi)
    Frac-->>Pipe: Table + "fracdiff_0.35"
    Pipe-->>Orch: Final Augmented PyArrow Table
```

---

## 7. Knowledge Check (10 Questions)

1. What abstract base class must all feature transformers inherit from?
2. How does `ZeroLeakageAudit` verify that a transformer has no lookahead bias?
3. What is the mathematical formula for Fractional Differentiation weights?
4. What output data structure is returned by `FeaturePipeline.transform()`?
5. Why are centered rolling windows prohibited in ATHENA?
6. Name 4 built-in feature transformers in ATHENA.
7. How does `RSIFeatureTransformer` handle initial warmup bars?
8. What unit format does `ATRFeatureTransformer` return?
9. Which module contains high-throughput NumPy/PyArrow kernels for feature calculations?
10. What exception is raised if data leakage is detected during feature pipeline execution?

---

## 8. Practical Exercises

### Exercise 6.1: Run Zero-Leakage Audit Unit Tests
Run `python -m pytest tests/statistical/test_zero_leakage.py` to observe how ATHENA detects and rejects flawed transformers with lookahead leakage.
