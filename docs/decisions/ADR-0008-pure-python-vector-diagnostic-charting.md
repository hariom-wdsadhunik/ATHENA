# ADR-0008: Pure-Python Vector Diagnostic Charting and Tearsheet Generation

**Status:** Accepted  
**Date:** 2026-09-20  
**Scope:** Reporting Subsystem / Research Visualization / Scientific Integrity (ENG-12)  
**Supersedes/Clarifies:** ENG-12 Design Correction Pass  

---

## 1. Context

Quantitative strategy evaluation and statistical validation engines (Walk-Forward, CPCV, Monte Carlo, and Hyperparameter Sweeps) produce rich high-dimensional artifacts. To enable rapid diagnosis and institutional review, these results must be visualized cleanly in research tearsheets (`tearsheet.html`, `report.md`, `report.json`, and `sweep_tearsheet.html`).

Historically, reporting in quantitative backtesters has suffered from three major flaws:
1. **Heavier Foreign Dependencies**: Heavy third-party libraries (`matplotlib`, `seaborn`, `plotly`, `wkhtmltopdf`, Chrome/Puppeteer) introduce native C-extension compilation issues, platform differences, large memory footprints, and security vulnerabilities.
2. **Scientific Compromise (Synthetic Mocking)**: Visualizers often fabricate random fallback data or smoothed interpolations when metrics are unavailable, violating scientific integrity.
3. **Statistical Distortion**: Deflated Sharpe Ratio (DSR) is frequently misrepresented as a "deflated Sharpe value" or haircut Sharpe ratio and plotted on the same scale as nominal Sharpe, obscuring the multiple testing penalty.

ATHENA requires a minimal, zero-dependency, mathematically rigorous vector charting architecture that enforces strict scientific truth.

---

## 2. Architectural Decisions

We establish the Pure-Python Vector Diagnostic Charting architecture governed by the following 8 decisions:

### Decision 1: Pure-Python Vector SVG Generation
- **Choice**: All diagnostic charts are implemented directly as clean, standards-compliant SVG strings via `SVGVisualizer` (`src/athena/reporting/visualizer.py`).
- **Rationale**: Zero external plotting dependencies. SVGs are lightweight, crisp at any display scaling, embed natively into HTML or Markdown (via base64 data URIs), and have zero native library dependencies.
- **Alternatives Considered**: Matplotlib / Seaborn (server headless backend) or Plotly (heavy JS bundle). Rejected due to heavy footprint, slow rendering, and dependency bloat.

### Decision 2: Zero Synthetic / Random Data Fallback
- **Choice**: Visualizers never generate mock, random, or interpolated data. When series are empty, single-point, or non-finite (`NaN`, `Inf`), `SVGVisualizer` emits an explicit fail-closed card (`DATA_UNAVAILABLE` or `INSUFFICIENT_SAMPLE_SIZE`).
- **Rationale**: Strict adherence to ATHENA scientific governance. Visualizations must reflect empirical ground truth without fabrication.
- **Alternatives Considered**: Placeholder noise curves. Rejected as scientifically deceptive.

### Decision 3: Probabilistic Contract for Deflated Sharpe Ratio (DSR)
- **Choice**: DSR is strictly treated and displayed as a probability $P \in [0, 1]$.
- **Rationale**: In accordance with Bailey and López de Prado (2014), DSR calculates $P(SR^* > 0 \mid N, V(\widehat{SR}), \gamma_3, \gamma_4)$. It is not a Sharpe ratio, not a deflated Sharpe value, and not a haircut.
- **Implementation**: Visualized using a dedicated probabilistic gauge with qualitative risk bands ($P < 0.50$ High Overfit Risk, $0.50 \le P < 0.95$ Moderate Confidence, $P \ge 0.95$ Statistically Significant). Explicitly reports when $N_{\text{valid\_sharpe}} < 2$ with `dsr_reliable = False`.

### Decision 4: Deterministic Min-Max Decimation for Large Time Series
- **Choice**: Series exceeding 1,000 timestamps are decimated using a deterministic two-pass min-max bucket algorithm (`decimate_min_max`).
- **Rationale**: Preserves all local extrema (peaks and troughs) critical for drawdown analysis while preventing SVG file bloat and DOM lag.
- **Alternatives Considered**: LTTB (Largest Triangle Three Buckets) or uniform stride sampling. Min-Max was selected because it strictly preserves global and local drawdowns.

### Decision 5: True Calendar-Month Compounding from Closing Equity
- **Choice**: Monthly return heatmap cells are computed strictly from closing equity deltas by calendar month using UTC timestamps.
- **Rationale**: Avoids arithmetic sum distortion from daily returns and guarantees exact accounting consistency with equity curves.

### Decision 6: Unification of Backtest Tearsheet Pipelines
- **Choice**: Refactor legacy `ReportGenerator` (`src/athena/reporting/tearsheet.py`) to delegate directly to `ResearchReportEngine`.
- **Rationale**: Ensures that backtests run through `PipelineRunner` automatically emit full institutional tearsheets—a standalone self-contained HTML report with responsive embedded SVG diagnostics (`tearsheet.html`), structured Markdown (`report.md`), and JSON metrics (`report.json`)—containing Walk-Forward, CPCV, and Monte Carlo diagnostics without dual maintenance.

### Decision 7: Multi-Experiment Sweep Tearsheet Generation
- **Choice**: Implement `SweepReportBuilder` and `SweepReportGenerator` (`src/athena/reporting/sweep.py`) generating `sweep_tearsheet.html`, `sweep_report.md`, and `sweep_report.json` under `artifacts/sweeps/<sweep_id>/`.
- **Rationale**: Gives hyperparameter sweeps first-class diagnostic tearsheets, ranking candidates and rendering parameter sensitivity scatters and DSR gauges.

### Decision 8: Defense-in-Depth Security Sandbox
- **Choice**:
  1. Content Security Policy headers (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';`) served on all HTML report endpoints and embedded in `<meta>` tags.
  2. Workspace UI renders tearsheets inside `<iframe sandbox="allow-same-origin">`.
  3. Server-side HTML escaping (`html.escape(..., quote=True)`) on all dynamic labels.
  4. Strict regex validation (`^[A-Za-z0-9_-]+$`) on experiment and sweep IDs to prevent directory traversal.
- **Rationale**: Tearsheets display dynamic metadata and parameters; sandboxing and escaping guarantee that malicious inputs cannot execute arbitrary scripts.

---

## 3. Consequences

### Positive
- Zero third-party visualization dependencies added to `pyproject.toml`.
- Deterministic analytical computations and deterministic chart geometry: all statistical metrics and SVG vector coordinate geometries are strictly deterministic across executions, while report files containing execution timestamps are not necessarily byte-identical (metadata differences such as generation timestamps must not be described as analytical differences).
- Standalone self-contained HTML reports with responsive embedded SVG diagnostics without reliance on external JavaScript execution or client-side chart libraries.
- Full diagnostic coverage for Walk-Forward, CPCV, Monte Carlo, and Sweeps.
- Absolute fidelity to statistical definitions (DSR probability contract).
- Secure, sandboxed HTML rendering across the API and Workspace UI.

### Negative / Trade-offs
- Pure-Python SVG generation requires manual coordinate transforms and SVG element math.
- Static vector charts do not provide client-side interactive pan/zoom (a deliberate architectural choice prioritizing zero external dependencies, security sandboxing with `script-src 'none'`, and self-contained static archiving).
