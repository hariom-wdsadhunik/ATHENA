# ENG-12: Diagnostic Charting & Tearsheet Visualizations

**Status:** Completed & Ratified  
**Repository:** `D:\Athena`
**Architecture Generation:** ATHENA v2  
**Related ADR:** [ADR-0008: Pure-Python Vector Diagnostic Charting and Tearsheet Generation](decisions/ADR-0008-pure-python-vector-diagnostic-charting.md)  
**Related Tasks:** ENG-08, ENG-09, ENG-10, ENG-11  

---

## 1. Executive Summary

ENG-12 establishes institutional-grade quantitative research reporting and diagnostic charting across the ATHENA platform. It replaces all preliminary charting placeholders with pure-Python vector SVG visualizers, unifies the backtest and validation reporting pipelines under `ResearchReportEngine`, introduces specialized multi-experiment sweep tearsheets via `SweepReportGenerator`, and guarantees strict scientific integrity with zero random/synthetic fallbacks and zero external plotting dependencies.

---

## 2. Core Architectural Pillars

### 2.1 Pure-Python Vector SVG Generation (Zero External Dependencies)
All diagnostic visualizations are generated as lightweight, standalone XML/SVG strings by `SVGVisualizer` (`src/athena/reporting/visualizer.py`):
- **Zero Third-Party Plotting Libraries**: No dependency on `matplotlib`, `seaborn`, `plotly`, `bokeh`, `altair`, or headless browser engines.
- **Embedded & Portable**: SVGs render natively in modern browsers, Markdown documents (as base64 data URIs), and HTML reports without external font or script dependencies.
- **Dark-Theme Cohesive Styling**: Standardized institutional palette (`#0f172a` canvas, `#1e293b` panels, `#38bdf8` equity, `#34d399` returns, `#f87171` drawdowns, `#f59e0b` warnings, `#94a3b8` muted text).

### 2.2 Scientific Integrity & Zero Synthetic Fallback
In accordance with ATHENA scientific governance:
- **No Mock or Synthetic Data**: `SVGVisualizer` contains zero calls to `np.random` or Python's `random` module (audited via AST in CI).
- **Fail-Closed Diagnostics**: When input data is empty, contains non-finite values (`NaN`, `Inf`), or fails sample size thresholds, `SVGVisualizer` renders an explicit diagnostic warning card (`DATA_UNAVAILABLE` or `INSUFFICIENT_SAMPLE_SIZE`) with actionable context rather than inventing synthetic curves.
- **Large-Series Min-Max Decimation**: Time series exceeding 1,000 points are decimated using a deterministic two-pass min-max bucket algorithm (`decimate_min_max`) that preserves extreme peaks and troughs without analytical distortion.
- **Compounded Monthly Returns**: Monthly returns are calculated strictly from calendar-month closing equity deltas using UTC timestamps:
  $$R_m = \frac{E_{\text{close}, m} - E_{\text{open}, m}}{E_{\text{open}, m}}$$

### 2.3 Strict Deflated Sharpe Ratio (DSR) Probabilistic Semantics
In alignment with Bailey & López de Prado (2014) and the ENG-11 DSR contract:
- DSR is **strictly a probability** $P \in [0, 1]$ representing the statistical confidence that the strategy's true Sharpe ratio exceeds zero after adjusting for multiple testing.
- DSR is never described as "Deflated Sharpe", a second Sharpe ratio, or a haircut value.
- DSR is never plotted on the same axis as nominal Sharpe.
- The `generate_sweep_dsr_diagnostic_svg` component displays a specialized probabilistic gauge $[0, 1.0]$ with qualitative confidence bands ($P < 0.50$ High Overfit Risk, $0.50 \le P < 0.95$ Moderate Confidence, $P \ge 0.95$ Statistically Significant) and displays explicit diagnostics when $N_{\text{valid\_sharpe}} < 2$ (`INSUFFICIENT_VARIANCE_SAMPLES`, `dsr_reliable = False`).

---

## 3. Diagnostic Visualization Suite

`SVGVisualizer` provides 10 purpose-built vector visualizations:

| Visualization Function | Subsystem | Description |
|---|---|---|
| `generate_equity_svg` | Backtest | Cumulative equity trajectory with initial capital baseline and peak indicators. |
| `generate_drawdown_svg` | Backtest | Underwater percentage drawdown area chart with max drawdown highlight. |
| `generate_returns_svg` | Backtest | Bar chart of periodic trade returns colored by sign. |
| `generate_monthly_heatmap_svg` | Backtest | Monthly return calendar matrix compounded from month-end closing equity. |
| `generate_walk_forward_folds_svg` | Validation | Horizontal chronological partition timeline showing IS train and OOS test windows per fold. |
| `generate_walk_forward_equity_svg` | Validation | Chained out-of-sample (OOS) equity curve concatenated across sequential walk-forward folds. |
| `generate_cpcv_paths_svg` | Validation | Deterministic quantile fan chart showing median, IQR (25–75%), and $\le 20$ paths reconstructed from Combinatorial Purged CV. |
| `generate_cpcv_sharpe_dist_svg` | Validation | Histogram and mean/median markers of annualized Sharpe ratios across all combinatorial paths. |
| `generate_monte_carlo_distribution_svg` | Validation | Frequency histogram of simulated bootstrap/shuffle returns with 95% confidence intervals ($q_{0.025}$, $q_{0.975}$). |
| `generate_sweep_parameter_scatter_svg` | Optimization | Parameter vs. performance (Sharpe ratio) scatter plot with best candidate highlight. |
| `generate_sweep_dsr_diagnostic_svg` | Optimization | DSR probability gauge ($[0, 1]$) with qualitative significance bands and trial variance diagnostics. |

---

## 4. Pipeline Unification & Report Generation

### 4.1 Backtest Tearsheets (`ResearchReportEngine`)
The legacy `ReportGenerator` (`src/athena/reporting/tearsheet.py`) now delegates directly to `ResearchReportEngine` (`src/athena/reporting/engine.py`). Whenever a backtest runs through `PipelineRunner`:
1. `EnhancedReportBuilder` extracts timestamps and equity curves from `SimulationResult` and assembles validation summaries (`WalkForwardSummaryData`, `CPCVSummaryData`, `MonteCarloSummaryData`).
2. `HTMLReportRenderer`, `MarkdownReportRenderer`, and `JSONReportRenderer` emit three canonical artifacts into the experiment directory (`artifacts/<experiment_id>/`):
   - `tearsheet.html`: Standalone self-contained HTML report with responsive embedded SVG diagnostics.
   - `report.md`: Markdown summary report with base64 embedded SVGs for GitHub / terminal viewing.
   - `report.json`: Machine-readable structured report data containing all metrics and validation records.

### 4.2 Multi-Experiment Sweep Tearsheets (`SweepReportGenerator`)
Sweeps executed via `ExperimentOrchestrator` automatically generate dedicated sweep tearsheets under `artifacts/sweeps/<sweep_id>/`:
- `sweep_tearsheet.html`: Complete sweep summary with candidate rankings, parameter scatter, DSR diagnostic gauge, and trial distributions.
- `sweep_report.md`: Structured Markdown report.
- `sweep_report.json`: Full Pydantic serialization of `SweepReportData`.

---

## 5. Security & Isolation Hardening

1. **Content Security Policy (CSP)**:
   All report HTML endpoints serve strict HTTP CSP headers and embedded `<meta>` tags:
   ```http
   Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';
   ```
2. **Iframe Sandboxing**:
   The Workspace UI (`src/athena/workspace/static/js/components/reports.js`) renders tearsheets inside an isolated iframe:
   ```html
   <iframe src="..." sandbox="allow-same-origin" ...></iframe>
   ```
   This strictly prevents script execution while allowing stylesheet and image rendering.
3. **HTML Sanitization**:
   All user-controlled dynamic strings (experiment IDs, parameter names, strategies) are server-side escaped using `html.escape(str, quote=True)` before HTML template interpolation.
4. **Path Traversal Guard**:
   Workspace report routes validate `experiment_id` and `sweep_id` against `^[A-Za-z0-9_-]+$`, blocking directory traversal attempts.

---

## 6. Verification & Test Coverage

The ENG-12 implementation is verified by 22 dedicated tests across 3 suites (in addition to the 718 existing repository tests):
- `tests/unit/test_reporting_validation_charts.py`: Verifies SVG generation and empty fallbacks for Walk-Forward, CPCV, and Monte Carlo charts.
- `tests/unit/test_reporting_sweep.py`: Verifies `SweepReportBuilder`, `SweepReportGenerator`, DSR gauges, parameter scatter, and Workspace REST endpoints.
- `tests/unit/test_reporting_integrity.py`: Verifies AST absence of synthetic/random generation, AST absence of third-party plotting imports, fail-closed fallback rendering, monthly equity compounding, and min-max decimation peak preservation.

---

## 7. Scope Compliance Record

Every file modified or created during ENG-12 is classified below. Incidental cleanup is strictly empty.

| File Path | Classification | One-Line Justification |
|---|---|---|
| `src/athena/reporting/visualizer.py` | REQUIRED FOR TASK OBJECTIVE | Implements 10 zero-dependency pure-Python vector SVG diagnostic charts with fail-closed cards, min-max decimation, and compounded monthly returns. |
| `src/athena/reporting/models.py` | REQUIRED FOR TASK OBJECTIVE | Defines validation summary data models (Walk-Forward, CPCV, Monte Carlo) and sweep reporting domain models. |
| `src/athena/reporting/builder.py` | REQUIRED FOR TASK OBJECTIVE | Extracts timestamps and equity curves from simulation results and constructs structured validation data summaries. |
| `src/athena/reporting/engine.py` | REQUIRED FOR TASK OBJECTIVE | Orchestrates tearsheet generation across Markdown, HTML, and JSON renderers with validation result extraction. |
| `src/athena/reporting/renderers.py` | REQUIRED FOR TASK OBJECTIVE | Implements HTML (with CSP and embedded SVGs), Markdown, and JSON renderers for backtest tearsheets. |
| `src/athena/reporting/tearsheet.py` | REQUIRED FOR TASK OBJECTIVE | Unifies backtest reporting by delegating legacy ReportGenerator to ResearchReportEngine. |
| `src/athena/reporting/sweep.py` | REQUIRED FOR TASK OBJECTIVE | Implements SweepReportBuilder and SweepReportGenerator emitting dedicated sweep tearsheet artifacts. |
| `src/athena/reporting/__init__.py` | REQUIRED FOR TOOLING COMPATIBILITY | Exports new reporting models and engines for package import parity. |
| `src/athena/orchestration/engine.py` | REQUIRED FOR TASK OBJECTIVE | Automatically triggers sweep tearsheet generation upon sweep completion. |
| `src/athena/runner.py` | REQUIRED FOR TOOLING COMPATIBILITY | Forwards experiment config to ReportGenerator so tearsheet engine has complete metadata. |
| `src/athena/workspace/server/routes/reports.py` | REQUIRED FOR TASK OBJECTIVE | Adds sweep report REST endpoints, CSP headers, and regex path safety validation. |
| `src/athena/workspace/static/js/components/reports.js` | REQUIRED FOR TASK OBJECTIVE | Enforces iframe sandboxing (`sandbox="allow-same-origin"`) for tearsheet viewing. |
| `tests/unit/test_reporting_validation_charts.py` | REQUIRED FOR TASK OBJECTIVE | Verifies SVG chart generation and fail-closed empty fallbacks for validation charts. |
| `tests/unit/test_reporting_sweep.py` | REQUIRED FOR TASK OBJECTIVE | Verifies sweep report generation, DSR probabilistic gauge, parameter scatter, and sweep REST endpoints. |
| `tests/unit/test_reporting_integrity.py` | REQUIRED FOR TASK OBJECTIVE | Verifies zero synthetic data (AST audit), zero foreign plotting imports (AST audit), monthly return compounding, and min-max decimation. |
| `docs/ENG_12_DIAGNOSTIC_CHARTING.md` | REQUIRED FOR TASK OBJECTIVE | Canonical technical documentation of diagnostic charting architecture and verification. |
| `docs/decisions/ADR-0008-pure-python-vector-diagnostic-charting.md` | REQUIRED FOR TASK OBJECTIVE | Architecture Decision Record ratifying pure-Python vector charting and tearsheets. |
| `docs/DECISION_LOG.md` | REQUIRED FOR TASK OBJECTIVE | Records decision log entry DL-0038 for ENG-12. |
| `TECHNICAL_DEBT.md` | REQUIRED FOR TASK OBJECTIVE | Updates ENG-12 status to Completed in technical debt registry. |
| `CHANGELOG.md` | REQUIRED FOR TASK OBJECTIVE | Documents ENG-12 additions under [Unreleased] section. |

**Incidental Cleanup**: None.

---

## 8. Manual Verification Guide

### 8.1 Commands
```powershell
# 1. Run dedicated ENG-12 unit test suite
pytest tests/unit/test_reporting_validation_charts.py tests/unit/test_reporting_sweep.py tests/unit/test_reporting_integrity.py -v

# 2. Run full repository test suite
pytest -q

# 3. Static type enforcement
mypy --strict src/athena

# 4. Code quality & linting
ruff check .

# 5. Git hygiene verification
git diff --check
```

### 8.2 Expected Outputs
- `pytest tests/unit/test_reporting_*.py`: 22 passed in < 5 seconds.
- `pytest -q`: 740 passed, 2 deselected in ~180-220 seconds.
- `mypy --strict src/athena`: `Success: no issues found in 224 source files`.
- `ruff check .`: `All checks passed!`.
- `git diff --check`: Return code 0 (no whitespace/line-ending issues).

### 8.3 Files to Inspect
- `src/athena/reporting/visualizer.py`: Verify all 10 `generate_*_svg` methods emit `<svg>` strings and use `_create_fallback_svg` on empty/invalid data.
- `src/athena/reporting/sweep.py`: Verify `SweepReportGenerator.generate_sweep_reports` emits `sweep_tearsheet.html`, `sweep_report.md`, and `sweep_report.json`.
- `src/athena/workspace/server/routes/reports.py`: Verify CSP headers and `ID_REGEX` regex guard.
- `src/athena/workspace/static/js/components/reports.js`: Line 122 iframe contains `sandbox="allow-same-origin"`.

### 8.4 Smoke Test
Run Python interactive session to generate an equity curve SVG:
```python
from athena.reporting.visualizer import SVGVisualizer
vis = SVGVisualizer()
svg = vis.generate_equity_svg([10000.0, 10200.0, 10150.0, 10500.0])
assert svg.startswith("<svg") and "</svg>" in svg
assert "10,500.00" in svg
```

### 8.5 Failure-State Test
Verify that empty inputs render fail-closed `DATA_UNAVAILABLE` cards:
```python
from athena.reporting.visualizer import SVGVisualizer
vis = SVGVisualizer()
svg = vis.generate_equity_svg([])
assert "DATA_UNAVAILABLE" in svg
assert "No valid data points available" in svg
```

### 8.6 Sweep-Report Test
Verify sweep report generation with DSR diagnostic gauge:
```python
from athena.reporting.visualizer import SVGVisualizer
vis = SVGVisualizer()
svg = vis.generate_sweep_dsr_diagnostic_svg(dsr_probability=0.962, best_nominal_sharpe=1.85, n_trials=50, n_valid_sharpe=50, sharpe_variance=0.25, dsr_reliable=True)
assert "0.962" in svg
assert "Statistically Significant" in svg
```

### 8.7 Security Check
Verify CSP headers and path traversal rejection via FastAPI TestClient:
```python
from fastapi.testclient import TestClient
from athena.workspace.server.app import create_workspace_app
client = TestClient(create_workspace_app())
# Traversal attack
res = client.get("/api/v1/reports/sweeps/../../etc/passwd")
assert res.status_code in (400, 404)
```

### 8.8 Success Criteria
- 100% vector SVG generation without matplotlib/seaborn/plotly imports.
- Zero mock or random numbers in visualizer.
- Strict $P \in [0, 1]$ DSR probability representation.
- Clean pass across pytest, mypy strict, and ruff.

---

## 9. Lessons Learned

1. **Engineering Principle Improved**:
   - Zero-dependency vector SVG generation provides permanent archival stability. Eliminating foreign plotting binaries avoids headless display server requirements, C-extension compatibility breaks, and runtime memory leaks in headless environments.
2. **Mistake Eliminated**:
   - Completely eradicated synthetic/random fallbacks. Earlier prototypes used random perturbations when series were empty; under the approved design, missing data now explicitly fails closed with actionable diagnostic cards (`DATA_UNAVAILABLE`, `INSUFFICIENT_SAMPLE_SIZE`).
3. **Contributor Guidance**:
   - Deflated Sharpe Ratio (DSR) must always be treated strictly as a probability $P \in [0, 1]$ and never conflated with or plotted alongside nominal Sharpe ratio. It represents the probability that the true Sharpe exceeds zero under multiple testing, not a "deflated Sharpe value".
4. **Coding Standard Reinforced**:
   - AST static analysis audits in unit tests (`test_reporting_integrity.py`) enforce non-negotiable architectural boundaries, guaranteeing that forbidden plotting libraries and random number generators cannot be introduced into reporting modules.

---

## 10. Definition of Done

- [x] **Charts Complete**: All 10 SVG diagnostic visualizers implemented and verified.
- [x] **Fail-Closed Behavior**: Missing, empty, or non-finite series emit explicit `DATA_UNAVAILABLE` / `INSUFFICIENT_SAMPLE_SIZE` cards.
- [x] **DSR Contract Preserved**: DSR rendered strictly as a probability $[0, 1]$ with qualitative confidence bands and trial variance diagnostics.
- [x] **CPCV Deterministic**: Quantile fan chart bounds ($\le 20$ paths, median, IQR) deterministically computed from reconstructed paths.
- [x] **Monthly-Return Semantics Preserved**: Calculated strictly from calendar-month closing equity deltas using UTC timestamps.
- [x] **Tests Passed**: 740/740 repository tests passing (including 22 dedicated reporting tests).
- [x] **Mypy Passed**: `mypy --strict src/athena` clean across 224 source files.
- [x] **Ruff Passed**: `ruff check .` clean across repository.
- [x] **Docs Complete**: `docs/ENG_12_DIAGNOSTIC_CHARTING.md` fully specified with architecture, verification guide, scope compliance, and lessons learned.
- [x] **ADR Complete**: `ADR-0008` updated with ratified determinism contract and HTML descriptions.
- [x] **Decision Log Complete**: `DL-0038` recorded in `docs/DECISION_LOG.md`.
- [x] **Changelog Complete**: `ENG-12` entry documented in `CHANGELOG.md`.
- [x] **Working Tree Clean**: All changes committed and verified.
