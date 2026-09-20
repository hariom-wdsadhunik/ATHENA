"""Unit tests for ATHENA Diagnostic Validation Charts (ENG-12).

Tests SVG generation for Walk-Forward folds, chained OOS equity, CPCV fan charts,
path Sharpe distributions, and Monte Carlo return distributions.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import numpy as np
import pyarrow as pa
import pytest

from athena.config import ExperimentConfig
from athena.reporting.builder import EnhancedReportBuilder
from athena.reporting.renderers import HTMLReportRenderer, MarkdownReportRenderer
from athena.reporting.visualizer import SVGVisualizer
from athena.simulation.result import SimulationResult


@pytest.fixture
def visualizer() -> SVGVisualizer:
    return SVGVisualizer()


def test_walk_forward_folds_svg_valid(visualizer: SVGVisualizer) -> None:
    """Test generating a Walk-Forward fold partition timeline SVG with valid folds."""
    svg = visualizer.generate_walk_forward_folds_svg(
        num_folds=5,
        window_type="rolling",
        train_window_size=300,
        test_window_size=100,
        step_size=100,
    )
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "Walk-Forward Fold Partitions" in svg
    assert "F1" in svg
    assert "F5" in svg
    assert "In-Sample Train" in svg
    assert "Out-of-Sample Test (OOS)" in svg


def test_walk_forward_folds_svg_empty(visualizer: SVGVisualizer) -> None:
    """Test Walk-Forward timeline SVG with 0 folds renders fail-closed card."""
    svg = visualizer.generate_walk_forward_folds_svg(
        num_folds=0,
        window_type="rolling",
        train_window_size=0,
        test_window_size=0,
        step_size=0,
    )
    assert "<svg" in svg
    assert "VALIDATION_METHOD_NOT_SELECTED" in svg or "DATA_UNAVAILABLE" in svg


def test_walk_forward_equity_svg_valid(visualizer: SVGVisualizer) -> None:
    """Test generating chained OOS equity SVG with valid data."""
    oos_equity = 10000.0 * np.cumprod(1.0 + np.array([0.01, -0.005, 0.02, 0.015, -0.01, 0.03]))
    svg = visualizer.generate_walk_forward_equity_svg(oos_equity)
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "Walk-Forward Out-of-Sample (OOS) Equity" in svg
    assert "path" in svg


def test_walk_forward_equity_svg_empty(visualizer: SVGVisualizer) -> None:
    """Test chained OOS equity with empty array renders fail-closed card."""
    svg = visualizer.generate_walk_forward_equity_svg(np.array([]))
    assert "<svg" in svg
    assert "DATA_UNAVAILABLE" in svg or "Zero OOS equity observations" in svg


def test_cpcv_paths_svg_valid(visualizer: SVGVisualizer) -> None:
    """Test generating CPCV deterministic fan chart SVG with 25 paths (capped at 20)."""
    # 25 paths of length 30
    paths = []
    for i in range(25):
        drift = -0.01 + 0.001 * i
        eq = 100000.0 * np.cumprod(1.0 + np.full(30, drift))
        mock_p = MagicMock()
        mock_p.equity_table = pa.Table.from_arrays([pa.array(eq)], names=["equity"])
        mock_p.sharpe_ratio = 1.0 + 0.05 * i
        mock_p.path_id = i
        paths.append(mock_p)

    svg = visualizer.generate_cpcv_paths_svg(paths)
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "CPCV Reconstructed Out-of-Sample Path Fan" in svg
    assert "Displaying 20 deterministic quantile paths" in svg
    assert "STATISTICAL NOTICE" in svg


def test_cpcv_paths_svg_empty(visualizer: SVGVisualizer) -> None:
    """Test CPCV fan chart with no paths renders fail-closed card."""
    svg = visualizer.generate_cpcv_paths_svg([])
    assert "<svg" in svg
    assert "DATA_UNAVAILABLE" in svg or "Zero path results" in svg


def test_cpcv_sharpe_dist_svg_valid(visualizer: SVGVisualizer) -> None:
    """Test CPCV path Sharpe distribution SVG."""
    sharpes = np.array([0.8, 1.2, 1.5, 1.8, 2.1, 0.5, 1.1, 1.7, 1.9, 2.3, 0.9])
    svg = visualizer.generate_cpcv_sharpe_dist_svg(sharpes, median_sharpe=1.5)
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "CPCV Out-of-Sample Path Sharpe Ratio Distribution" in svg
    assert "Median SR: 1.50" in svg


def test_cpcv_sharpe_dist_svg_empty(visualizer: SVGVisualizer) -> None:
    """Test CPCV path Sharpe distribution with empty array renders fail-closed card."""
    svg = visualizer.generate_cpcv_sharpe_dist_svg(np.array([]), median_sharpe=0.0)
    assert "<svg" in svg
    assert "DATA_UNAVAILABLE" in svg or "Zero valid path Sharpe ratios" in svg


def test_monte_carlo_distribution_svg_valid(visualizer: SVGVisualizer) -> None:
    """Test Monte Carlo distribution SVG with 500 simulated returns."""
    returns = np.linspace(-0.15, 0.35, 500)
    svg = visualizer.generate_monte_carlo_distribution_svg(
        returns,
        metric_name="Return",
        confidence_interval=(-0.05, 0.25),
        method="Bootstrap",
    )
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "Monte Carlo Resampled Return Distribution" in svg
    assert "Bootstrap" in svg
    assert "5%" in svg
    assert "95%" in svg


def test_monte_carlo_distribution_svg_empty(visualizer: SVGVisualizer) -> None:
    """Test Monte Carlo distribution with empty returns renders fail-closed card."""
    svg = visualizer.generate_monte_carlo_distribution_svg(np.array([]))
    assert "<svg" in svg
    assert "DATA_UNAVAILABLE" in svg or "Zero observations" in svg


def test_integrated_validation_builder_and_renderers() -> None:
    """Test integrated builder & renderers with Walk-Forward, CPCV, and Monte Carlo models."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(hours=i) for i in range(50)]
    equity = 100000.0 * np.exp(np.linspace(0, 0.05, 50))
    equity_table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(equity, type=pa.float64()),
        ],
        names=["timestamp", "equity"],
    )

    trades_table = pa.Table.from_pydict({
        "pnl": [100.0, -50.0, 150.0],
        "entry_time": ["2025-01-01T01:00:00Z", "2025-01-01T02:00:00Z", "2025-01-01T03:00:00Z"],
        "exit_time": ["2025-01-01T01:30:00Z", "2025-01-01T02:30:00Z", "2025-01-01T03:30:00Z"],
        "duration": [30, 30, 30],
        "return_pct": [0.01, -0.005, 0.015],
    })

    sim_res = SimulationResult(
        equity_curve=equity_table,
        trades_table=trades_table,
        positions_table=pa.Table.from_pydict({"position_units": [0.0] * 50}),
        initial_capital=100000.0,
    )

    # Mock WalkForwardResult
    mock_wf_fold = MagicMock()
    mock_wf_fold.sharpe_ratio = 1.6
    mock_wf_res = MagicMock()
    mock_wf_res.num_folds = 5
    mock_wf_res.window_type = "rolling"
    mock_wf_res.train_window_size = 200
    mock_wf_res.test_window_size = 50
    mock_wf_res.step_size = 50
    mock_wf_res.fold_results = [mock_wf_fold] * 5
    mock_wf_res.aggregated_oos_equity = equity_table
    mock_wf_res.probabilistic_sharpe_ratio = 0.92
    mock_wf_res.deflated_sharpe_ratio = 0.88
    mock_wf_res.p_value = 0.02
    mock_wf_res.is_statistically_significant = True

    # Mock CPCVResult
    mock_path = MagicMock()
    mock_path.equity_table = equity_table
    mock_path.sharpe_ratio = 1.7
    mock_path.path_id = 1
    mock_cpcv_res = MagicMock(spec=["n_splits", "k_test_folds", "num_paths", "path_results", "median_sharpe_ratio", "sharpe_ratio_std", "probabilistic_sharpe_ratio", "deflated_sharpe_ratio", "p_value", "is_statistically_significant"])
    mock_cpcv_res.n_splits = 6
    mock_cpcv_res.k_test_folds = 2
    mock_cpcv_res.num_paths = 15
    mock_cpcv_res.path_results = [mock_path] * 15
    mock_cpcv_res.median_sharpe_ratio = 1.7
    mock_cpcv_res.sharpe_ratio_std = 0.2
    mock_cpcv_res.probabilistic_sharpe_ratio = 0.95
    mock_cpcv_res.deflated_sharpe_ratio = 0.90
    mock_cpcv_res.p_value = 0.01
    mock_cpcv_res.is_statistically_significant = True

    # Mock MonteCarloResult
    mock_mc_res = MagicMock(spec=["iterations", "confidence_level", "mean_return", "median_return", "worst_case_return", "best_case_return", "probability_of_loss", "probability_exceeding_target", "confidence_interval", "return_distribution", "max_drawdown_distribution", "sharpe_distribution", "probabilistic_sharpe_ratio", "deflated_sharpe_ratio", "p_value", "is_statistically_significant", "resampling_method"])
    mock_mc_res.resampling_method = "Bootstrap"
    mock_mc_res.iterations = 1000
    mock_mc_res.confidence_level = 0.95
    mock_mc_res.mean_return = 0.12
    mock_mc_res.median_return = 0.11
    mock_mc_res.worst_case_return = -0.05
    mock_mc_res.best_case_return = 0.28
    mock_mc_res.probability_of_loss = 0.04
    mock_mc_res.probability_exceeding_target = 0.85
    mock_mc_res.confidence_interval = (0.02, 0.22)
    mock_mc_res.return_distribution = np.linspace(-0.05, 0.28, 1000)
    mock_mc_res.max_drawdown_distribution = np.linspace(0.01, 0.15, 1000)
    mock_mc_res.sharpe_distribution = np.linspace(0.5, 2.5, 1000)
    mock_mc_res.probabilistic_sharpe_ratio = 0.97
    mock_mc_res.deflated_sharpe_ratio = 0.93
    mock_mc_res.p_value = 0.005
    mock_mc_res.is_statistically_significant = True

    config = ExperimentConfig.model_validate({
        "experiment_id": "EXP_VAL_CHARTS_001",
        "researcher": "Quant Tester",
        "dataset": {
            "source_uri": "mock.parquet",
            "symbol": "BTC-USD",
            "timeframe": "1h",
            "start_date": "2025-01-01T00:00:00Z",
            "end_date": "2025-01-03T02:00:00Z",
        },
        "feature_pipeline": {"transformers": [{"name": "RollingZScoreTransformer", "parameters": {"window": 20}}]},
        "strategy": {"class_name": "MockStrategy", "parameters": {}},
        "simulation": {"initial_capital": 100000.0},
        "validation": {"mode": "walk_forward"},
    })

    builder = EnhancedReportBuilder()

    # Build with Walk-Forward
    data_wf = builder.build(config=config, sim_result=sim_res, val_result=mock_wf_res)
    assert data_wf.statistical_validation.walk_forward_summary is not None
    assert any(v.name == "walk_forward_folds" for v in data_wf.visualizations)
    assert any(v.name == "walk_forward_oos_equity" for v in data_wf.visualizations)

    # Build with CPCV
    data_cpcv = builder.build(config=config, sim_result=sim_res, val_result=mock_cpcv_res)
    assert data_cpcv.statistical_validation.cpcv_summary is not None
    assert any(v.name == "cpcv_path_fan" for v in data_cpcv.visualizations)
    assert any(v.name == "cpcv_sharpe_distribution" for v in data_cpcv.visualizations)

    # Build with Monte Carlo
    data_mc = builder.build(config=config, sim_result=sim_res, val_result=mock_mc_res)
    assert data_mc.statistical_validation.monte_carlo_summary is not None
    assert any(v.name == "monte_carlo_distribution" for v in data_mc.visualizations)

    # Verify HTML and Markdown rendering contains validation cards
    html_wf = HTMLReportRenderer().render(data_wf)
    assert "Walk-Forward Validation Summary" in html_wf
    assert "Walk-Forward Fold Partitions" in html_wf

    html_cpcv = HTMLReportRenderer().render(data_cpcv)
    assert "CPCV Validation Summary" in html_cpcv

    html_mc = HTMLReportRenderer().render(data_mc)
    assert "Monte Carlo Resampling Summary" in html_mc

    md_wf = MarkdownReportRenderer().render(data_wf)
    assert "### Walk-Forward Validation" in md_wf
