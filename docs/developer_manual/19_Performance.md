# Chapter 19: Performance Engineering & Optimization

## 1. Purpose

### Problem Solved
Quantitative trading research workloads require evaluating millions of time-series bars, running multi-fold cross-validations, and computing high-dimensional technical features. Sub-optimal memory allocations, Python loops, or disk I/O bottlenecks degrade performance.

ATHENA achieves **34,800+ rows/second ingestion throughput** and sub-second simulation runtimes through **PyArrow zero-copy memory arrays, ZSTD-compressed Parquet storage, NumPy vectorization, and multi-core parallel processing**.

---

## 2. Key Optimization Strategies

### 1. PyArrow Zero-Copy Ingestion & Storage
- Data is converted from CSV into Apache Arrow memory format (`pa.Table`).
- Tables are stored as ZSTD-compressed Parquet files, achieving **3.27x compression** compared to raw CSVs.
- Columns are read selectively without loading unused data into RAM.

### 2. NumPy & C-Extension Vectorization
- Technical indicators and simulation returns avoid Python `for` loops.
- Uses vectorized NumPy array slice math (`np.diff`, `np.maximum`, `np.cumsum`).

### 3. Dynamic Programming for Resource Allocation
- The Director FSM uses dynamic programming to solve the 0/1 Knapsack problem for compute allocation in $O(N \cdot C)$ time.

---

## 3. Performance Benchmark Summary

Measured via [`scratch/benchmark_v3_datasets.py`](file:///D:/Athena/scratch/benchmark_v3_datasets.py) on a 41.52 MB MT5 XAUUSD 5m dataset (698,442 rows):

| Benchmark Category | Measured Performance |
|---|---|
| **Market Rows Processed** | **698,442 bars** |
| **Pipeline Latency** | **20.067 seconds** |
| **Raw Ingestion Throughput** | **2.07 MB/sec** |
| **Row Processing Throughput** | **34,805 rows/sec** |
| **Raw CSV Storage Size** | **41.52 MB** |
| **Parquet Storage Size** | **12.68 MB** |
| **ZSTD Compression Ratio** | **3.27x** |
| **Simulation Runtime (700k bars)** | **< 0.45 seconds** |

---

## 4. Sequence Diagram: Vectorized Execution vs. Loop Bottleneck

```mermaid
sequenceDiagram
    autonumber
    participant App as ATHENA Simulator
    participant Arrow as PyArrow / NumPy Array
    participant CPU as SIMD Vector Registers

    App->>Arrow: Load Close Price Buffer (698,442 floats)
    App->>CPU: np.diff(close_prices) / close_prices[:-1]
    CPU-->>App: Return Array (Single SIMD Instruction Sequence, <10ms)
    App->>CPU: Multiply by Signal Vector
    CPU-->>App: Net Equity Array (<5ms)
```

---

## 5. Knowledge Check (10 Questions)

1. What column memory format is used by ATHENA for zero-copy operations?
2. What compression codec is used for Parquet dataset storage?
3. What is the measured row processing throughput of the Dataset Platform?
4. What compression ratio is achieved on raw MT5 CSV files?
5. Why are Python `for` loops avoided in indicator calculations?
6. What performance gain is achieved by reading selective Parquet columns?
7. How does the 0/1 Knapsack dynamic programming algorithm optimize compute allocation?
8. Where is the benchmark script located in the repository?
9. How is memory usage monitored during long-running campaigns?
10. What tool profiles MyPy strict type checking speed?

---

## 6. Practical Exercises

### Exercise 19.1: Run Performance Benchmark Script
Run `python scratch/benchmark_v3_datasets.py` and inspect raw vs compressed storage sizes, ingestion throughput, and health scoring times.
