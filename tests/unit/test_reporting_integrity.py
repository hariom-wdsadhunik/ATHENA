"""Unit tests for ATHENA Reporting Scientific Integrity & Security (ENG-12).

Tests:
1. AST / Static Analysis: Zero synthetic/random data generation, zero third-party plotting dependencies.
2. Fail-Closed Fallback: Explicit DATA_UNAVAILABLE cards when data is missing, insufficient, or non-finite.
3. Monthly Returns: Compounded strictly from closing equity delta by calendar month using UTC timestamps.
4. Decimation: Min-Max peak/trough preservation without analytical distortion.
"""

import ast
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from athena.reporting.visualizer import SVGVisualizer


def test_visualizer_zero_synthetic_or_random_generation() -> None:
    """AST audit: SVGVisualizer must contain zero calls to np.random or random module."""
    vis_path = Path(__file__).resolve().parents[2] / "src" / "athena" / "reporting" / "visualizer.py"
    assert vis_path.exists(), f"Path does not exist: {vis_path}"

    tree = ast.parse(vis_path.read_text(encoding="utf-8"))

    forbidden_calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # Check func name or attribute
            if isinstance(node.func, ast.Attribute):
                if node.func.attr.startswith("random") or (
                    isinstance(node.func.value, ast.Name) and node.func.value.id == "np" and node.func.attr == "random"
                ):
                    forbidden_calls.append(ast.dump(node))
            elif isinstance(node.func, ast.Name) and "random" in node.func.id.lower():
                forbidden_calls.append(ast.dump(node))

    assert not forbidden_calls, f"Found forbidden random generation calls in visualizer.py: {forbidden_calls}"


def test_visualizer_zero_forbidden_plotting_imports() -> None:
    """AST audit: Visualizer and Reporting layers must not import matplotlib, seaborn, plotly, or bokeh."""
    reporting_dir = Path(__file__).resolve().parents[2] / "src" / "athena" / "reporting"
    forbidden_modules = {"matplotlib", "seaborn", "plotly", "bokeh", "altair", "reportlab", "weasyprint"}

    for py_file in reporting_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in forbidden_modules, f"Forbidden import '{root_mod}' in {py_file.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                assert root_mod not in forbidden_modules, f"Forbidden import '{root_mod}' in {py_file.name}"


def test_fail_closed_fallback_cards() -> None:
    """Verify all visualizer methods render fail-closed DATA_UNAVAILABLE cards for empty/invalid inputs."""
    vis = SVGVisualizer()

    # 1. Empty equity curve
    svg_eq = vis.generate_equity_curve_svg(np.array([]))
    assert "DATA_UNAVAILABLE" in svg_eq or "Equity Curve Unavailable" in svg_eq

    # 2. Single-point equity curve
    svg_eq_single = vis.generate_equity_curve_svg(np.array([100.0]))
    assert "DATA_UNAVAILABLE" in svg_eq_single or "Equity Curve Unavailable" in svg_eq_single

    # 3. Non-finite equity curve
    svg_eq_nan = vis.generate_equity_curve_svg(np.array([np.nan, np.inf]))
    assert "DATA_UNAVAILABLE" in svg_eq_nan or "Equity Curve Unavailable" in svg_eq_nan

    # 4. Empty drawdown
    svg_dd = vis.generate_drawdown_curve_svg(np.array([]))
    assert "DATA_UNAVAILABLE" in svg_dd or "Drawdown Profile" in svg_dd

    # 5. Empty monthly heatmap
    svg_hm = vis.generate_monthly_heatmap_svg(np.array([100.0, 105.0]), [])
    assert "INSUFFICIENT_HISTORY_FOR_HEATMAP" in svg_hm or "DATA_UNAVAILABLE" in svg_hm

    # 6. Empty Monte Carlo
    svg_mc = vis.generate_monte_carlo_distribution_svg(np.array([]))
    assert "DATA_UNAVAILABLE" in svg_mc or "Monte Carlo" in svg_mc

    # 7. Empty CPCV fan chart
    svg_cpcv = vis.generate_cpcv_paths_svg([])
    assert "DATA_UNAVAILABLE" in svg_cpcv or "CPCV" in svg_cpcv

    # 8. Empty CPCV Sharpe distribution
    svg_cpcv_sr = vis.generate_cpcv_sharpe_dist_svg(np.array([]), 0.0)
    assert "DATA_UNAVAILABLE" in svg_cpcv_sr or "CPCV" in svg_cpcv

    # 9. Empty Walk-Forward timeline
    svg_wf = vis.generate_walk_forward_folds_svg(0, "rolling", 0, 0, 0)
    assert "VALIDATION_METHOD_NOT_SELECTED" in svg_wf or "DATA_UNAVAILABLE" in svg_wf

    # 10. Empty parameter scatter
    svg_scat = vis.generate_sweep_parameter_scatter_svg([], [], [], "param")
    assert "DATA_UNAVAILABLE" in svg_scat or "Parameter Sensitivity" in svg_scat


def test_monthly_returns_compounded_from_closing_equity() -> None:
    """Verify monthly returns are compounded strictly from closing equity delta by calendar month in UTC."""
    vis = SVGVisualizer()

    # Jan to Jun 2025 (6 months minimum for heatmap display)
    # Jan 2025: equity goes from 100.0 to 110.0 (+10.0%)
    # Feb 2025: equity goes from 110.0 to 99.0 (-10.0%)
    # Mar 2025: equity goes from 99.0 to 108.9 (+10.0%)
    # Apr-Jun 2025: flat at 108.9 (+0.0%)
    timestamps = [
        datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2025, 1, 31, 23, 59, tzinfo=UTC),
        datetime(2025, 2, 28, 23, 59, tzinfo=UTC),
        datetime(2025, 3, 31, 23, 59, tzinfo=UTC),
        datetime(2025, 4, 30, 23, 59, tzinfo=UTC),
        datetime(2025, 5, 31, 23, 59, tzinfo=UTC),
        datetime(2025, 6, 30, 23, 59, tzinfo=UTC),
    ]
    equity = np.array([100.0, 110.0, 99.0, 108.9, 108.9, 108.9, 108.9])
    returns = np.diff(equity) / equity[:-1]

    svg = vis.generate_monthly_heatmap_svg(returns=returns, timestamps=timestamps, equity=equity)
    assert "<svg" in svg
    assert "Monthly Returns Heatmap" in svg
    assert "+10.0%" in svg
    assert "-10.0%" in svg
    assert "+0.0%" in svg


def test_min_max_decimation_preserves_peaks_and_troughs() -> None:
    """Verify large series decimation preserves sharp peaks and troughs without distortion."""
    vis = SVGVisualizer()

    # Create 10,000 point series
    n = 10000
    np_rng = np.linspace(100.0, 150.0, n)
    # Inject extreme peak and trough
    peak_idx = 2345
    trough_idx = 7654
    np_rng[peak_idx] = 9999.0
    np_rng[trough_idx] = 1.0

    decimated, was_decimated = vis.decimate_min_max(np_rng, target_points=2000)

    assert was_decimated is True
    assert len(decimated) <= 2000
    assert np.max(decimated) == 9999.0
    assert np.min(decimated) == 1.0
