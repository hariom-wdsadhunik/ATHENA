# Chapter 25: Framework Glossary & Quantitative Definitions

## 1. Terminology Index

- **ATR (Average True Range)**: Technical volatility indicator measuring market price expansion over period $N$.
- **Bayes Factor**: The ratio of the likelihood of observed strategy performance under the alpha hypothesis versus the null hypothesis.
- **Calmar Ratio**: Ratio of annualised return to maximum drawdown percentage.
- **CPCV (Combinatorial Purged Cross-Validation)**: Validation methodology partitioning time-series into combinatorial group paths with purging and embargoing.
- **Dataset Health Score**: Deterministic quality metric ($0.0 - 100.0$) evaluating duplicate timestamps, gap count, and OHLC logic errors.
- **DSR (Deflated Sharpe Ratio)**: Statistical Sharpe ratio adjustment accounting for non-normality and selection bias under multiple testing.
- **Embargoing**: Removal of training bars immediately following a test fold to eliminate autoregressive correlation leakage.
- **EVOI (Expected Value of Information)**: Metric measuring expected entropy reduction in bits gained by executing a specific research experiment.
- **Fractional Differentiation**: Stationarity-preserving transformation method maintaining long memory by applying non-integer order differentiation.
- **Knapsack Compute Allocation**: Dynamic programming optimization algorithm allocating candidate backtest jobs to finite CPU/RAM worker capacity.
- **Linear Drag Slippage**: Market impact model charging execution slippage proportional to return volatility and position size changes.
- **Lookahead Bias**: Data leakage occurring when future price information is used in past feature calculations or signal evaluations.
- **Pareto Frontier**: Set of non-dominated strategy candidates where no strategy exists with both higher Sharpe ratio and lower max drawdown.
- **PBO (Probability of Backtest Overfitting)**: Probability that the in-sample optimal strategy performs below median in out-of-sample testing.
- **PSR (Probabilistic Sharpe Ratio)**: Probability that an estimated Sharpe ratio exceeds a benchmark threshold given return skewness and kurtosis.
- **Purging**: Removal of training samples whose target evaluation windows overlap with testing sample windows.
- **RSI (Relative Strength Index)**: Momentum oscillator measuring velocity and magnitude of price changes on a scale of $0$ to $100$.
- **SignalSeries**: Immutable data container storing time-series target portfolio allocation weights $[-1.0, +1.0]$.
- **Sortino Ratio**: Ratio of annualised return to downside risk deviation.
- **Zero Live Trading Invariant**: Safety rule stating ATHENA is strictly a research and backtesting framework requiring human approval sign-off for external promotion.
- **ZSTD (Zstandard)**: Fast lossless real-time data compression algorithm used for storing Arrow Parquet dataset files.

---

## 2. Knowledge Check (10 Questions)

1. Define the Probabilistic Sharpe Ratio (PSR).
2. What is the difference between Purging and Embargoing?
3. What is the mathematical definition of the Calmar Ratio?
4. Explain the concept of the Pareto Frontier in strategy selection.
5. What is Fractional Differentiation and why is it useful in quantitative finance?
6. Define Probability of Backtest Overfitting (PBO).
7. What does an EVOI score of 0 bits indicate?
8. What is the Linear Drag Model?
9. How is the Sortino Ratio different from the Sharpe Ratio?
10. What is the Zero Live Trading Invariant?
