"""Unit tests for ATHENA Multi-Experiment Sweep Reporting Engine (ENG-11 / ENG-12).

Tests SweepReportBuilder, SweepReportGenerator, DSR probabilistic gauge,
parameter scatter visualization, and Workspace sweep endpoints.
"""

import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from athena.orchestration.models import SweepResult, SweepStatus, TrialResult, TrialStatus
from athena.reporting.models import SweepReportData
from athena.reporting.sweep import SweepReportBuilder, SweepReportGenerator
from athena.reporting.visualizer import SVGVisualizer
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context


@pytest.fixture
def sample_sweep_result() -> SweepResult:
    """Fixture producing deterministic SweepResult with 10 trials."""
    trials: list[TrialResult] = []
    sharpes = [1.2, 2.4, 0.8, -0.5, 1.9, 2.1, 1.5, 0.3, 1.7, 2.0]
    for i, sr in enumerate(sharpes):
        t = TrialResult(
            trial_id=f"trial_{i:03d}",
            trial_index=i,
            parameters={"lookback": 10 + i * 5, "threshold": 1.5 + 0.1 * i},
            status=TrialStatus.COMPLETED,
            nominal_sharpe=sr,
            metrics={
                "sharpe_ratio": sr,
                "total_return": 0.05 * sr,
                "max_drawdown": 0.15 - 0.02 * sr,
                "win_rate": 0.50 + 0.05 * sr,
            },
        )
        trials.append(t)

    return SweepResult(
        sweep_id="SWEEP_TEST_001",
        status=SweepStatus.COMPLETED,
        search_type="grid",
        search_seed=42,
        configuration_digest="abc123hash",
        n_planned=10,
        n_attempted=10,
        n_successful=10,
        n_failed=0,
        n_valid_sharpe=10,
        trials_count=10,
        best_trial_id="trial_001",
        best_nominal_sharpe=2.4,
        best_dsr=0.965,
        sharpe_variance=float(np.var(sharpes, ddof=1)),
        dsr_reliable=True,
        trials=trials,
    )


def test_sweep_report_builder(sample_sweep_result: SweepResult) -> None:
    """Test SweepReportBuilder constructs validated SweepReportData with correct DSR bounds."""
    builder = SweepReportBuilder()
    data = builder.build(
        sweep_result=sample_sweep_result,
        strategy_name="MeanReversion",
        symbol="BTCUSDT",
        timeframe="1h",
    )

    assert isinstance(data, SweepReportData)
    assert data.sweep_id == "SWEEP_TEST_001"
    assert data.strategy_name == "MeanReversion"
    assert data.total_candidates_evaluated == 10
    assert data.valid_sharpe_candidates == 10
    assert data.best_nominal_sharpe == 2.4
    assert data.dsr_probability is not None
    # Scientific contract: DSR is strictly a probability in [0, 1]
    assert 0.0 <= data.dsr_probability <= 1.0
    assert data.dsr_reliable is True
    assert len(data.top_candidates) == 10
    # Top candidate should be best nominal Sharpe
    assert data.top_candidates[0].sharpe_ratio == 2.4

    # Visualizations present
    assert any(v.name == "sweep_parameter_scatter" for v in data.visualizations)
    assert any(v.name == "sweep_dsr_diagnostic" for v in data.visualizations)


def test_sweep_dsr_diagnostic_gauge_svg() -> None:
    """Test DSR probabilistic gauge SVG rendering distinguishes nominal Sharpe from DSR probability."""
    vis = SVGVisualizer()
    svg = vis.generate_sweep_dsr_diagnostic_svg(
        best_nominal_sharpe=2.45,
        best_dsr=0.965,
        trials_count=50,
        n_valid_sharpe=48,
        sharpe_variance=0.35,
        dsr_reliable=True,
        diagnostic=None,
    )

    assert "<svg" in svg
    assert "</svg>" in svg
    assert "NOMINAL SHARPE / DSR DIAGNOSTIC" in svg
    assert "BEST NOMINAL SHARPE" in svg
    assert "Deflated Sharpe Ratio (DSR) Probability Score" in svg
    assert "0.9650 (PASSED)" in svg
    assert "95% Significance Gate" in svg
    assert "RELIABLE" in svg


def test_sweep_dsr_diagnostic_gauge_unreliable() -> None:
    """Test DSR gauge with unreliable flag shows cautionary badge."""
    vis = SVGVisualizer()
    svg = vis.generate_sweep_dsr_diagnostic_svg(
        best_nominal_sharpe=1.5,
        best_dsr=0.60,
        trials_count=5,
        n_valid_sharpe=3,
        sharpe_variance=0.01,
        dsr_reliable=False,
        diagnostic="Insufficient valid trials",
    )

    assert "<svg" in svg
    assert "UNRELIABLE" in svg
    assert "Insufficient valid trials" in svg


def test_sweep_parameter_scatter_svg(sample_sweep_result: SweepResult) -> None:
    """Test parameter scatter SVG renders points and axes."""
    vis = SVGVisualizer()
    builder = SweepReportBuilder(vis)
    data = builder.build(sample_sweep_result)

    param_vals = [c.params.get("lookback") for c in data.top_candidates]
    sharpes = [c.sharpe_ratio for c in data.top_candidates]
    statuses = ["COMPLETED"] * len(data.top_candidates)

    svg = vis.generate_sweep_parameter_scatter_svg(
        param_values=param_vals,
        sharpes=sharpes,
        statuses=statuses,
        param_name="lookback",
    )
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "Parameter Sensitivity: lookback vs Nominal Sharpe" in svg
    assert "circle" in svg


def test_sweep_report_generator_file_emission(sample_sweep_result: SweepResult, tmp_path: Path) -> None:
    """Test SweepReportGenerator emits HTML tearsheet, Markdown, and JSON artifacts."""
    gen = SweepReportGenerator()
    out_dir = tmp_path / "sweeps" / "SWEEP_TEST_001"
    paths = gen.generate_sweep_reports(
        sweep_result=sample_sweep_result,
        output_dir=out_dir,
        strategy_name="TrendFollowing",
        symbol="ETHUSDT",
        timeframe="15m",
    )

    assert paths["tearsheet_html"].exists()
    assert paths["report_md"].exists()
    assert paths["report_json"].exists()

    # Verify HTML tearsheet content
    html_text = paths["tearsheet_html"].read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert "Content-Security-Policy" in html_text
    assert "SWEEP_TEST_001" in html_text
    assert "Deflated Sharpe Ratio (DSR) Probability" in html_text
    assert "Top 20 Evaluated Candidates" in html_text
    assert "<svg" in html_text

    # Verify Markdown report content
    md_text = paths["report_md"].read_text(encoding="utf-8")
    assert "# ATHENA Multi-Experiment Sweep Report" in md_text
    assert "SWEEP_TEST_001" in md_text
    assert "data:image/svg+xml;base64," in md_text
    assert "Best Nominal Sharpe" in md_text
    assert "Top Candidates" in md_text

    # Verify JSON report content
    json_text = paths["report_json"].read_text(encoding="utf-8")
    parsed = json.loads(json_text)
    assert parsed["sweep_id"] == "SWEEP_TEST_001"
    assert parsed["best_nominal_sharpe"] == 2.4
    assert parsed["total_candidates_evaluated"] == 10


def test_workspace_sweep_routes(tmp_path: Path) -> None:
    """Test Workspace FastAPI endpoints for sweep tearsheet and markdown."""
    reset_workspace_context()
    app = create_workspace_app(root_dir=tmp_path)
    client = TestClient(app)

    # 1. Invalid ID format (directory traversal attempt)
    resp_bad = client.get("/api/v1/reports/sweeps/../../etc/passwd")
    assert resp_bad.status_code in (400, 404)

    resp_bad2 = client.get("/api/v1/reports/sweeps/bad!id")
    assert resp_bad2.status_code == 400
    assert "Invalid sweep ID format" in resp_bad2.json()["detail"]

    # 2. Non-existent sweep
    resp_404 = client.get("/api/v1/reports/sweeps/NON_EXISTENT_SWEEP")
    assert resp_404.status_code == 404

    # 3. Existing sweep tearsheet
    sweep_dir = tmp_path / "artifacts" / "sweeps" / "SWEEP_LIVE_001"
    sweep_dir.mkdir(parents=True, exist_ok=True)
    html_file = sweep_dir / "sweep_tearsheet.html"
    html_file.write_text("<!DOCTYPE html><html><body><h1>ATHENA Sweep Tearsheet</h1></body></html>", encoding="utf-8")
    md_file = sweep_dir / "sweep_report.md"
    md_file.write_text("# ATHENA Sweep Report\n\nContent", encoding="utf-8")

    resp_html = client.get("/api/v1/reports/sweeps/SWEEP_LIVE_001")
    assert resp_html.status_code == 200
    assert "Content-Security-Policy" in resp_html.headers
    assert "default-src 'none'" in resp_html.headers["Content-Security-Policy"]
    assert "ATHENA Sweep Tearsheet" in resp_html.text

    resp_md = client.get("/api/v1/reports/sweeps/SWEEP_LIVE_001/markdown")
    assert resp_md.status_code == 200
    assert "# ATHENA Sweep Report" in resp_md.text
