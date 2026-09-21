# ADR-0010: Scale-Dependent Volatility Estimator Infrastructure for Prospective Research Programs

## Status
IMPLEMENTED ARCHITECTURE (Awaiting Research Lead Ratification for Future Program Specifications)

## Context
In ATHENA Research Program R002, Gate 2 evaluated timeframe consistency across $1\text{m}, 5\text{m}, 15\text{m}$, and $1\text{h}$ candles using the Normalized Session Range ($\text{NSR} = (H - L) / O$). Empirical testing revealed identical session ranges across timeframes for complete data sessions. As formally recognized in `TECHNICAL_DEBT.md` (ENG-34), `docs/V1_1_BACKLOG.md`, and Decision Log entry `DL-0032`, this concordance is a mathematical artifact of the extremum operator over a fixed interval:
$$\max_{t \in [T_0, T_1]} H_t = \max_{k \in \mathcal{K}} \left( \max_{t \in \text{bar}_k} H_t \right)$$
Fixed-window extremum statistics are insensitive to the path taken by prices between session boundaries and cannot detect physical scale dependence, diffusion speed variations, or market microstructure noise.

To enable prospective research programs (e.g., R003+) to measure the true physical scaling behavior of price paths across sampling frequencies $\Delta t$, dedicated, reusable, scale-dependent volatility infrastructure is required.

## Decision
1. **Mathematical Estimator Core**:
   - **Realized Variance (RV)**:
     $$RV = \sum_{k=1}^N r_k^2, \quad r_k = \ln(P_k / P_{k-1})$$
     Evaluated strictly in IEEE 754 64-bit float precision using pairwise summation (`math.fsum`). Enforces $RV \ge 0.0$; negative values within $-10^{-15}$ tolerance are clamped to $0.0$, while larger negatives raise an exception.
   - **Realized Volatility (RVOL)**:
     $$RVOL = \sqrt{RV}$$
     Emitted as raw, unannualized standard deviation alongside RV.
   - **Bipower Variation (BV)**:
     $$BV = \frac{\pi}{2} \left(\frac{N}{N-1}\right) \sum_{k=2}^N |r_k| |r_{k-1}|$$
     Jump-robust continuous variation diagnostic under Brownian semimartingale plus finite-activity jump assumptions. Accompanied by jump variation $JV = \max(0.0, RV - BV)$.
2. **Explicit Scale Semantics**:
   - Separates and strictly distinguishes:
     - `SAMPLING_INTERVAL` ($\Delta t$): distance between price observations used for returns.
     - `AGGREGATION_HORIZON` ($\tau$): time span represented by an aggregated return.
     - `ROLLING_WINDOW`: number of observations used by an estimator.
3. **Session and Gap Isolation**:
   - Intersession breaks, weekend gaps (Friday close to Monday open), and overnight halts are **never** included as standard intraday $\Delta t$ returns.
   - Intersession returns are tracked and reported in separate metadata containers (`intersession_variance`, `intersession_return_count`).
   - Returns are only computed across contiguous observations. Intraday missing bars increment `missing_return_count` without forward-filling or fabricating synthetic prices.
4. **Deterministic Scale Sampling & Subsampling**:
   - Non-overlapping aggregation groups high-frequency bars into integer-multiple target scales.
   - Deterministic shifted-grid subsampling averages realized variance across all $k$ partition shifts without stochastic components.
5. **Multi-Scale Diagnostics**:
   - `VolatilitySignatureAnalyzer` evaluates $RV(\Delta t)$ across an ordered scale spectrum to diagnose microstructure noise inflation as $\Delta t \to 0$.
   - `VarianceScalingEstimator` calculates multi-horizon variance ratios $VR(q)$ and OLS scaling exponent $\alpha = 2H$ with explicit interpretation disclaimers stating that $\alpha$ is a descriptive scaling diagnostic, not causal proof of momentum or mean-reversion.
6. **Provenance & Determinism**:
   - Every result is accompanied by a `ScaleProvenance` object containing calculation parameters, observation counts, completeness ratios, and a SHA-256 identity hash free of nondeterministic wall-clock timestamps.
7. **Strict Fail-Closed Semantics**:
   - Non-chronological timestamps, duplicates, non-finite values (`NaN`, `Inf`), non-positive prices, and invalid scale ratios trigger explicit domain errors (`TimestampOrderError`, `InvalidPriceError`, `UnsupportedScaleError`, `InsufficientObservationsError`).
   - Zero silent fallback to alternative scales or synthetic prices.
8. **Preservation of Historical Assets**:
   - Research Programs R001 and R002 remain permanently immutable.
   - ENG-34 does not alter R002 Gate 2 results post-hoc, preventing Texas Sharpshooter fallacies.

## Architecture Decision Validation

### 1. Why This Architecture Was Selected
- **Scientific Integrity**: Replaces deceptive extremum invariance with true path-dependent quadratic variation.
- **Fail-Closed Safety**: Eliminates data contamination risks by refusing to interpolate or forward-fill missing financial data.
- **Zero Lookahead & Zero Leakage**: Strictly causal, chronological calculations isolated within well-defined session boundaries.
- **Modularity**: Completely decoupled from live trading, broker feeds, and frozen historical programs, enabling frictionless composition in future research programs.

### 2. Alternatives Considered
- **Option A (Retrospective R002 Revision)**: Modify Gate 2 in R002 post-hoc. *Rejected: Violates scientific governance. Completed research hypotheses and empirical records must remain immutable.*
- **Option B (OHLC Range Estimators Only, e.g. Garman-Klass / Parkinson)**: Rely exclusively on intraday bar ranges. *Rejected: Range estimators inherit extremum discretization biases and cannot diagnose microstructure noise at fine scales.*
- **Option C (External Third-Party Libraries)**: Incorporate external packages for realized volatility. *Rejected: Violates ATHENA's minimal-dependency policy, strict typing (`mypy --strict`), and frozen Pydantic v2 immutability guarantees.*

### 3. Trade-offs
- **High-Frequency Data Requirement**: Accurate multi-scale signature analysis requires dense, high-frequency intraday bars (e.g., M1) with high completeness.
- **Microstructure Sensitivity**: Estimating RV at 1-minute or sub-minute intervals exposes the metric to bid-ask bounce; addressed through explicit Bipower Variation and signature plot diagnostics.

### 4. Future Extensions (Deferred to v1.2)
- Two-Scale Realized Variance (TSRV)
- Realized Kernels (Barndorff-Nielsen et al.)
- Pre-averaged noise-robust volatility estimators
