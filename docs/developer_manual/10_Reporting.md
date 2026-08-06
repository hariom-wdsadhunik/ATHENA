# Chapter 10: Reporting Engine & Visualizations

## 1. Purpose

### Problem Solved
Quantitative research reports must present equity curves, drawdown series, trade distributions, and statistical validation metrics in clean formats suitable for both automated inspection and human review.

The **Reporting Engine** (`src/athena/reporting/`) generates HTML TearSheets, vector SVG visualizers, Markdown summary reports, and JSON metrics snapshots.

---

## 2. Architecture & File Structure

```
src/athena/reporting/
├── __init__.py          # Reporting exports
├── generator.py         # ReportGenerator master coordinator
├── tearsheet.py         # Standalone HTML TearSheet builder
├── svg.py               # Pure Python vector SVG chart visualizer
└── snapshots.py         # JSON metric snapshot registry & serializer
```

---

## 3. Vector SVG Visualizer (`src/athena/reporting/svg.py`)

Generating charts without third-party binary dependencies (like Matplotlib/Gnuplot) ensures ATHENA runs in zero-dependency server environments. `SVGVisualizer` constructs pure SVG vector XML elements:
- **Equity Curve Chart**: Gradient-filled polyline charting account equity growth.
- **Drawdown Underwater Chart**: Red-shaded polygon displaying drawdown percentage.
- **Monthly Return Heatmap**: Color-coded SVG grid of monthly returns.

```python
class SVGVisualizer:
    """Pure Python SVG chart generator."""

    def render_equity_curve(self, timestamps: list[str], equity: list[float]) -> str:
        """Generates standalone SVG XML string for equity curve."""
        # 1. Scale timestamps and equity values to viewBox (800x400)
        # 2. Construct polyline points
        # 3. Add background grid lines & axes
        # 4. Return valid SVG XML string
```

---

## 4. Standalone HTML TearSheet (`src/athena/reporting/tearsheet.py`)

Constructs a self-contained single-file HTML TearSheet containing inline SVG charts, summary statistics tables, top drawdown breakdown, and statistical validation scores.

---

## 5. Sequence Diagram: Report Generation

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant Rep as ReportGenerator
    participant SVG as SVGVisualizer
    participant Tear as TearSheetBuilder

    Orch->>Rep: generate_report(experiment_result)
    Rep->>SVG: render_equity_curve(equity_data)
    SVG-->>Rep: SVG XML String
    Rep->>SVG: render_drawdown_chart(drawdown_data)
    SVG-->>Rep: SVG XML String
    Rep->>Tear: build_tearsheet(metrics, svg_charts)
    Tear-->>Rep: HTML TearSheet Document
    Rep->>Rep: Export Markdown & JSON Snapshots
    Rep-->>Orch: ReportArtifacts (HTML, MD, JSON)
```

---

## 6. Knowledge Check (10 Questions)

1. What formats are exported by `ReportGenerator`?
2. Why does `SVGVisualizer` use pure Python string generation instead of Matplotlib?
3. What visual charts are embedded in an HTML TearSheet?
4. How is the drawdown underwater chart styled in the TearSheet?
5. Which module manages JSON metric snapshots?
6. Can TearSheets be viewed without a web server?
7. How does `ReportGenerator` format floating-point percentages?
8. Where are report artifacts saved on disk?
9. What information is included in the top drawdown table?
10. Which function exports a Markdown summary report?

---

## 7. Practical Exercises

### Exercise 10.1: Run Reporting Unit Tests
Run `python -m pytest tests/unit/test_storage_reporting.py` to verify SVG chart rendering, Markdown generation, and TearSheet building.
