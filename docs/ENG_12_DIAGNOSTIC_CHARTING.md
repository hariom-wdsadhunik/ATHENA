# ENG-12: Diagnostic Charting & Tearsheet Visualizations

**Status:** Completed & Ratified  
**Repository:** D:\Athena  
**Architecture Generation:** ATHENA v2  
**Related ADR:** [ADR-0008: Pure-Python Vector Diagnostic Charting and Tearsheet Generation](decisions/ADR-0008-pure-python-vector-diagnostic-charting.md)  
**Related Tasks:** ENG-08, ENG-09, ENG-10, ENG-11  

---

## 1. Executive Summary

ENG-12 establishes institutional-grade quantitative research reporting and diagnostic charting across the ATHENA platform. It replaces all preliminary charting placeholders with pure-Python vector SVG visualizers, unifies the backtest and validation reporting pipelines under ResearchReportEngine, introduces specialized multi-experiment sweep tearsheets via SweepReportGenerator, and guarantees strict scientific integrity with zero random/synthetic fallbacks and zero external plotting dependencies.

---

## 2. Core Architectural Pillars

### 2.1 Pure-Python Vector SVG Generation (Zero External Dependencies)
All diagnostic visualizations are generated as lightweight, standalone XML/SVG strings by SVGVisualizer (src/athena/reporting/visualizer.py):
- **Zero Third-Party Plotting Libraries**: No dependency on matplotlib, seaborn, plotly, okeh, ltair, or headless browser engines.
- **Embedded & Portable**: SVGs render natively in modern browsers, Markdown documents (as base64 data URIs), and HTML reports without external font or script dependencies.
- **Dark-Theme Cohesive Styling**: Standardized institutional palette (#0f172a canvas, #1e293b panels, #38bdf8 equity, #34d399 returns, #f87171 drawdowns, #f59e0b warnings, #94a3b8 muted text).

### 2.2 Scientific Integrity & Zero Synthetic Fallback
In accordance with ATHENA scientific governance:
- **No Mock or Synthetic Data**: SVGVisualizer contains zero calls to 
p.random or Python's andom module (audited via AST in CI).
- **Fail-Closed Diagnostics**: When input data is empty, contains non-finite values (NaN, Inf), or fails sample size thresholds, SVGVisualizer renders an explicit diagnostic warning card (DATA_UNAVAILABLE or INSUFFICIENT_SAMPLE_SIZE) with actionable context rather than inventing synthetic curves.
- **Large-Series Min-Max Decimation**: Time series exceeding 1,000 points are decimated using a deterministic two-pass min-max bucket algorithm (decimate_min_max) that preserves extreme peaks and troughs without analytical distortion.
- **Compounded Monthly Returns**: Monthly returns are calculated strictly from calendar-month closing equity deltas using UTC timestamps:
  R_m = \frac{E_{\text{close}, m} - E_{\text{open}, m}}{E_{\text{open}, m}}

### 2.3 Strict Deflated Sharpe Ratio (DSR) Probabilistic Semantics
In alignment with Bailey & López de Prado (2014) and the ENG-11 DSR contract:
- DSR is **strictly a probability**  \in [0, 1]$ representing the statistical confidence that the strategy's true Sharpe ratio exceeds zero after adjusting for multiple testing.
- DSR is never described as Deflated Sharpe, a second Sharpe ratio, or a haircut value.
- DSR is never plotted on the same axis as nominal Sharpe.
- The generate_sweep_dsr_diagnostic_svg component displays a specialized probabilistic gauge $[0, 1.0]$ with qualitative confidence bands ( < 0.50$ High Overfit Risk, .50 \le P < 0.95$ Moderate Confidence,  \ge 0.95$ Statistically Significant) and displays explicit diagnostics when {\text{valid\_sharpe}} < 2$ (INSUFFICIENT_VARIANCE_SAMPLES, dsr_reliable = False).

---

## 3. Diagnostic Visualization Suite

SVGVisualizer provides 10 purpose-built vector visualizations:

| Visualization Function | Subsystem | Description |
|---|---|---|
| generate_equity_svg | Backtest | Cumulative equity trajectory with initial capital baseline and peak indicators. |
| generate_drawdown_svg | Backtest | Underwater percentage drawdown area chart with max drawdown highlight. |
| generate_returns_svg | Backtest | Bar chart of periodic trade returns colored by sign. |
| generate_monthly_heatmap_svg | Backtest | Monthly return calendar matrix compounded from month-end closing equity. |
| generate_walk_forward_folds_svg | Validation | Horizontal chronological partition timeline showing IS train and OOS test windows per fold. |
| generate_walk_forward_equity_svg | Validation | Chained out-of-sample (OOS) equity curve concatenated across sequential walk-forward folds. |
| generate_cpcv_paths_svg | Validation | Deterministic quantile fan chart showing median, IQR (25–75%), and $\le 20$ paths reconstructed from Combinatorial Purged CV. |
| generate_cpcv_sharpe_dist_svg | Validation | Histogram and mean/median markers of annualized Sharpe ratios across all combinatorial paths. |
| generate_monte_carlo_distribution_svg | Validation | Frequency histogram of simulated bootstrap/shuffle returns with 95% confidence intervals ({0.025}$, {0.975}$). |
| generate_sweep_parameter_scatter_svg | Optimization | Parameter vs. performance (Sharpe ratio) scatter plot with best candidate highlight. |
| generate_sweep_dsr_diagnostic_svg | Optimization | DSR probability gauge ($[0, 1]$) with qualitative significance bands and trial variance diagnostics. |

---

## 4. Pipeline Unification & Report Generation

### 4.1 Backtest Tearsheets (ResearchReportEngine)
The legacy ReportGenerator (src/athena/reporting/tearsheet.py) now delegates directly to ResearchReportEngine (src/athena/reporting/engine.py). Whenever a backtest runs through PipelineRunner:
1. EnhancedReportBuilder extracts timestamps and equity curves from SimulationResult and assembles validation summaries (WalkForwardSummaryData, CPCVSummaryData, MonteCarloSummaryData).
2. HTMLReportRenderer, MarkdownReportRenderer, and JSONReportRenderer emit three canonical artifacts into the experiment directory (rtifacts/<experiment_id>/):
   - 	earsheet.html: Standalone interactive HTML report with embedded responsive vector SVGs.
   - eport.md: Markdown summary report with base64 embedded SVGs for GitHub / terminal viewing.
   - eport.json: Machine-readable structured report data containing all metrics and validation records.

### 4.2 Multi-Experiment Sweep Tearsheets (SweepReportGenerator)
Sweeps executed via ExperimentOrchestrator automatically generate dedicated sweep tearsheets under rtifacts/sweeps/<sweep_id>/:
- sweep_tearsheet.html: Complete sweep summary with candidate rankings, parameter scatter, DSR diagnostic gauge, and trial distributions.
- sweep_report.md: Structured Markdown report.
- sweep_report.json: Full Pydantic serialization of SweepReportData.

---

## 5. Security & Isolation Hardening

1. **Content Security Policy (CSP)**:
   All report HTML endpoints serve strict HTTP CSP headers and embedded <meta> tags:
   `http
   Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';
   `
2. **Iframe Sandboxing**:
   The Workspace UI (src/athena/workspace/static/js/components/reports.js) renders tearsheets inside an isolated iframe:
   `html
   <iframe src=... sandbox=allow-same-origin ...></iframe>
   `
   This strictly prevents script execution while allowing stylesheet and image rendering.
3. **HTML Sanitization**:
   All user-controlled dynamic strings (experiment IDs, parameter names, strategies) are server-side escaped using html.escape(str, quote=True) before HTML template interpolation.
4. **Path Traversal Guard**:
   Workspace report routes validate experiment_id and sweep_id against ^[A-Za-z0-9_-]+$, blocking directory traversal attempts.

---

## 6. Verification & Test Coverage

The ENG-12 implementation is verified by 22 dedicated tests across 3 suites (in addition to the 718 existing repository tests):
- 	ests/unit/test_reporting_validation_charts.py: Verifies SVG generation and empty fallbacks for Walk-Forward, CPCV, and Monte Carlo charts.
- 	ests/unit/test_reporting_sweep.py: Verifies SweepReportBuilder, SweepReportGenerator, DSR gauges, parameter scatter, and Workspace REST endpoints.
- 	ests/unit/test_reporting_integrity.py: Verifies AST absence of synthetic/random generation, AST absence of third-party plotting imports, fail-closed fallback rendering, monthly equity compounding, and min-max decimation peak preservation.
