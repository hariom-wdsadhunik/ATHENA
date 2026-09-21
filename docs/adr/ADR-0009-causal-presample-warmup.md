# ADR-0009: Causal Pre-Sample Warm-Up Architecture for Research Volatility Estimators

## Status
IMPLEMENTED ARCHITECTURE (Awaiting Research Lead Ratification for Future Program Specifications)

## Context
During ATHENA Research Program R002, Day 0 of the Gate 4 Lag-1 ATR regime filter fell back to contemporaneous True Range ($TR_0 = H_0 - L_0$) due to the lack of a pre-sample lead-in window (`DEF-R002-04`). An independent scientific audit confirmed this defect had negligible statistical impact across the macroscopic sample ($N \ge 572$, impact $< 0.2\%$, zero impact on tercile classifications), and R002 was formally concluded with verdict `PASS WITH SCIENTIFIC QUALIFICATIONS`.

However, to guarantee complete causal purity in future research programs (R003+) and eliminate any boundary condition where contemporaneous session information could influence that day's volatility regime classification, a dedicated pre-sample warm-up infrastructure is required.

## Decision
1. **Canonical Minimum Warm-Up**:
   - The canonical minimum pre-sample window is $K \ge 14$ trading days (`CANONICAL_MINIMUM_WARMUP_DAYS = 14`).
   - 14 trading days is mathematically necessary to initialize the initial arithmetic mean of True Ranges prior to Day 0.
2. **Optional Target Warm-Up**:
   - $K = 28$ trading days is supported as an optional engineering target/configuration to reduce initial cold-start influence (providing approximately 87.3% attenuation of the initial state under Wilder's recursive smoothing).
   - $K = 28$ is **NOT** a mandatory research standard and must not be treated as ratified until formally approved by the Research Lead in future study specifications.
3. **Strict Causal Output Contract**:
   - For every evaluated study day $i$, the emitted volatility proxy is:
     $$\text{output}[i] = \text{ATR}_{14} \text{ available at the beginning of study day } i = \text{ATR}_{14, i-1} \in \mathcal{F}_{i-1}$$
   - No contemporaneous $H_i$, $L_i$, $C_i$, or intraday session information from study day $i$ enters $\text{output}[i]$.
4. **Mandatory Fail-Closed Semantics**:
   - If available pre-sample trading days $< \text{warmup\_days\_required}$, the calculator raises `InsufficientPreSampleError` and execution halts immediately.
   - Zero study results, zero checkpoints, and zero Gate 4 outputs are emitted.
   - No `fail_closed=False` runtime switch is exposed. Silent sample truncation and fallback estimation are strictly prohibited.
5. **Architectural Reuse & Separation of Concerns**:
   - ResearchSpecification owns `warmup_days_required`, `study_start_date`, and `study_end_date`.
   - The dataset layer exposes available observations and depth without imposing scientific policy.
   - `CausalATRCalculator` consumes existing chronological domain objects (`TradingDayBlock` or `DailyBar`) without duplicating session aggregation logic.
   - R001 and R002 source code, tests, and empirical artifacts remain permanently frozen and immutable.

## Architecture Decision Validation

### 1. Why This Architecture Was Selected
- **Zero Lookahead & Zero Leakage**: Strictly enforces $V_i \in \mathcal{F}_{i-1}$ across 100% of study observations.
- **Composition Over Duplication**: Reuses existing robust session-building logic from R001/R002, preventing redundant market parsing code.
- **Fail-Closed Safety**: Eliminates the risk of silent data degradation, ensuring that research runs with deficient data halt explicitly rather than emitting contaminated findings.
- **Historical Immutability**: Resides in `src/athena/research/common/`, leaving frozen R001 and R002 code and empirical hashes untouched.

### 2. Alternatives Considered
- **Option A (Status Quo Fallback)**: Continue using contemporaneous $H_0 - L_0$ on Day 0. *Rejected: Violates temporal causality on boundary days.*
- **Option B (Silent Sample Truncation)**: Automatically drop the first 14 days of the study sample. *Rejected: Violates sample governance; the dataset layer must not silently alter research boundaries.*
- **Option C (Synthetic Boundary Reflection)**: Fabricate synthetic bars backwards from Day 0. *Rejected: Epistemologically unacceptable; violates ATHENA's strict rule against synthetic production research data.*
- **Option D (Mandatory 28-Day Standard)**: Hardcode 28 days as a mandatory requirement for all pipelines. *Rejected: 28 days has not been ratified by the Research Lead; the canonical backlog requirement is 14 days.*

### 3. Trade-offs
- **Lead-In Data Requirement**: Studies evaluated against datasets starting abruptly must define `study_start_date` after the pre-sample window, or acquire earlier historical data via institutional exports (`ENG-35`).
- **Strict Inflexibility**: By disallowing runtime fallback switches, datasets with even 1 missing bar in the warm-up window fail closed, requiring clean data ingestion.
