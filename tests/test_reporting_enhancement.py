"""Comprehensive Test Suite for ATHENA v2 Research Report Enhancement Engine (ENG-12).

Covers unit testing of quantitative analytics, SVG visualizers, renderers, property-based
hypothesis testing, and report artifact snapshot verification.
"""

import json
import tempfile
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest
from hypothesis import given
from hypothesis import strategies as st

from athena.config import ExperimentConfig
from athena.models.research import Metric, ValidationResult
from athena.reporting import (
    EnhancedReportBuilder,
    HTMLReportRenderer,
    JSONReportRenderer,
    MarkdownReportRenderer,
    ResearchReportEngine,
)
from athena.reporting.analytics import (
    compute_cagr,
    compute_calmar_ratio,
    compute_consecutive_streaks,
    compute_expectancy,
    compute_exposure_time,
    compute_profit_factor,
    compute_sortino_ratio,
    compute_tail_risk,
    extract_top_drawdowns,
    extract_top_trades,
)
from athena.reporting.visualizer import SVGVisualizer
from athena.simulation.result import SimulationResult

# ==============================================================================
# 1. UNIT TESTS — QUANTITATIVE ANALYTICS
# ==============================================================================

def test_compute_cagr() -> None:
    # 10,000 -> 12,100 over 504 bars (2 years)
    cagr = compute_cagr(10000.0, 12100.0, 504, 252.0)
    assert pytest.approx(cagr, abs=1e-3) == 0.10  # ~10% CAGR
    assert compute_cagr(0.0, 100.0, 100) == 0.0


def test_compute_sortino_ratio() -> None:
    returns = np.array([0.02, -0.01, 0.015, -0.005, 0.03])
    sortino = compute_sortino_ratio(returns)
    assert sortino > 0.0
    assert compute_sortino_ratio(np.array([])) == 0.0


def test_compute_calmar_ratio() -> None:
    assert compute_calmar_ratio(0.20, 0.10) == 2.0
    assert compute_calmar_ratio(0.15, 0.0) == 0.0


def test_compute_profit_factor() -> None:
    pnls = np.array([100.0, -50.0, 200.0, -50.0])
    pf = compute_profit_factor(pnls)
    assert pf == 3.0  # 300 / 100 = 3.0
    assert compute_profit_factor(np.array([100.0, 50.0])) == 150.0


def test_compute_expectancy() -> None:
    pnls = np.array([100.0, -50.0, 150.0, -100.0])
    exp_val = compute_expectancy(pnls)
    assert exp_val == 25.0


def test_compute_exposure_time() -> None:
    positions = np.array([1.0, 0.0, -1.0, 0.0])
    exp_pct = compute_exposure_time(positions)
    assert exp_pct == 0.50


def test_compute_consecutive_streaks() -> None:
    pnls = np.array([10.0, 20.0, 30.0, -5.0, -10.0, 15.0])
    max_wins, max_losses = compute_consecutive_streaks(pnls)
    assert max_wins == 3
    assert max_losses == 2


def test_compute_tail_risk() -> None:
    np.random.seed(42)
    returns = np.random.normal(0.001, 0.02, 500)
    var_95, cvar_95, skew, kurt = compute_tail_risk(returns)
    assert var_95 > 0.0
    assert cvar_95 >= var_95
    assert isinstance(skew, float)
    assert isinstance(kurt, float)


def test_extract_top_drawdowns() -> None:
    equity = np.array([100.0, 105.0, 90.0, 95.0, 110.0, 80.0, 115.0])
    avg_dd, top_dds = extract_top_drawdowns(equity, top_n=3)
    assert avg_dd > 0.0
    assert len(top_dds) >= 1
    assert top_dds[0].depth > 0.0


def test_extract_top_trades() -> None:
    trades_data = {
        "pnl": pa.array([100.0, -200.0, 500.0, -50.0, 300.0]),
        "entry_time": pa.array(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]),
        "exit_time": pa.array(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-06"]),
        "duration": pa.array([1, 1, 1, 1, 1]),
        "return_pct": pa.array([0.01, -0.02, 0.05, -0.005, 0.03]),
    }
    table = pa.Table.from_pydict(trades_data)
    best, worst = extract_top_trades(table, top_n=2)
    assert len(best) == 2
    assert len(worst) == 2
    assert best[0].pnl == 500.0
    assert worst[0].pnl == -200.0


# ==============================================================================
# 2. UNIT TESTS — SVG VISUALIZER & RENDERERS
# ==============================================================================

def test_svg_visualizer() -> None:
    vis = SVGVisualizer()
    equity = np.array([10000.0, 10500.0, 10200.0, 10800.0])
    returns = np.array([0.05, -0.028, 0.058])
    artifacts = vis.generate_all_visualizations(equity, returns)
    assert len(artifacts) == 6
    for art in artifacts:
        assert "<svg" in art.svg_content
        assert art.base64_uri.startswith("data:image/svg+xml;base64,")


def test_renderers_and_report_engine() -> None:
    config = ExperimentConfig.model_validate({
        "experiment_id": "EXP_ENG12_TEST",
        "researcher": "Quant Research",
        "dataset": {"source_uri": "test.parquet", "symbol": "BTCUSDT", "timeframe": "1h", "start_date": "2025-01-01T00:00:00Z", "end_date": "2025-01-02T00:00:00Z"},
        "feature_pipeline": {"transformers": [{"name": "RollingZScoreTransformer", "parameters": {"window": 20}}]},
        "strategy": {"class_name": "MeanReversionStrategy", "parameters": {}},
        "simulation": {"initial_capital": 10000.0},
        "validation": {"mode": "statistical"},
    })

    sim_res = SimulationResult(
        equity_curve=pa.Table.from_pydict({"equity": [10000.0, 10200.0, 10100.0, 10500.0]}),
        trades_table=pa.Table.from_pydict({"pnl": [200.0, -100.0, 400.0], "entry_time": ["T1", "T2", "T3"], "exit_time": ["T2", "T3", "T4"]}),
        positions_table=pa.Table.from_pydict({"position_units": [0.0, 1.0, -1.0, 0.0]}),
        initial_capital=10000.0,
    )

    val_res = ValidationResult(
        experiment_id="EXP_ENG12_TEST",
        probabilistic_sharpe_ratio=0.98,
        deflated_sharpe_ratio=0.96,
        p_value=0.04,
        is_statistically_significant=True,
        metrics=[Metric(name="sharpe_ratio", value=1.8)],
    )

    engine = ResearchReportEngine()
    report_data = engine.generate_report_data(config, sim_res, val_res, execution_time=1.23)

    assert report_data.executive_summary.experiment_id == "EXP_ENG12_TEST"
    assert report_data.performance_metrics.total_trades == 3
    assert report_data.statistical_validation.is_statistically_significant is True

    md_str = MarkdownReportRenderer().render(report_data)
    assert "# ATHENA v2 Quantitative Research Report" in md_str
    assert "Probabilistic Sharpe Ratio" in md_str

    html_str = HTMLReportRenderer().render(report_data)
    assert "<!DOCTYPE html>" in html_str
    assert "ATHENA v2 Quantitative Research Tearsheet" in html_str

    json_str = JSONReportRenderer().render(report_data)
    parsed = json.loads(json_str)
    assert parsed["executive_summary"]["experiment_id"] == "EXP_ENG12_TEST"

    with tempfile.TemporaryDirectory() as tmp_dir:
        paths = engine.generate_reports(config, sim_res, val_res, output_dir=tmp_dir)
        assert Path(paths["report_md"]).exists()
        assert Path(paths["tearsheet_html"]).exists()
        assert Path(paths["report_json"]).exists()


# ==============================================================================
# 3. PROPERTY-BASED TESTS (HYPOTHESIS)
# ==============================================================================

@given(st.lists(st.floats(min_value=-1000.0, max_value=1000.0, allow_nan=False, allow_infinity=False), min_size=1, max_size=50))
def test_hypothesis_streaks_non_negative(pnl_list: list[float]) -> None:
    pnls = np.array(pnl_list)
    wins, losses = compute_consecutive_streaks(pnls)
    assert wins >= 0
    assert losses >= 0


@given(st.lists(st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False), min_size=2, max_size=50))
def test_hypothesis_exposure_bounded(signals_list: list[float]) -> None:
    sigs = np.array(signals_list)
    exp_pct = compute_exposure_time(sigs)
    assert 0.0 <= exp_pct <= 1.0


# ==============================================================================
# 4. SNAPSHOT TESTS
# ==============================================================================

def test_report_snapshot_structure() -> None:
    builder = EnhancedReportBuilder()
    config = ExperimentConfig.model_validate({
        "experiment_id": "EXP_SNAPSHOT_001",
        "researcher": "Quant Research",
        "dataset": {"source_uri": "snapshot.parquet", "symbol": "ETHUSDT", "timeframe": "15m", "start_date": "2025-01-01T00:00:00Z", "end_date": "2025-01-02T00:00:00Z"},
        "feature_pipeline": {"transformers": [{"name": "RollingZScoreTransformer", "parameters": {"window": 20}}]},
        "strategy": {"class_name": "MomentumStrategy", "parameters": {}},
        "simulation": {"initial_capital": 50000.0},
        "validation": {"mode": "cpcv"},
    })

    sim_res = SimulationResult(
        equity_curve=pa.Table.from_pydict({"equity": [50000.0, 52000.0, 51500.0, 53500.0]}),
        trades_table=pa.Table.from_pydict({"pnl": [], "entry_time": [], "exit_time": []}, schema=pa.schema([("pnl", pa.float64()), ("entry_time", pa.string()), ("exit_time", pa.string())])),
        positions_table=pa.Table.from_pydict({"position_units": [1.0, 1.0, 0.0, 0.0]}),
        initial_capital=50000.0,
    )

    val_res = ValidationResult(
        experiment_id="EXP_SNAPSHOT_001",
        probabilistic_sharpe_ratio=0.99,
        deflated_sharpe_ratio=0.97,
        p_value=0.01,
        is_statistically_significant=True,
    )

    data = builder.build(config, sim_res, val_res, execution_time=0.45)

    md = MarkdownReportRenderer().render(data)
    assert "EXP_SNAPSHOT_001" in md
    assert "ETHUSDT" in md
    assert "MomentumStrategy" in md

    html = HTMLReportRenderer().render(data)
    assert "EXP_SNAPSHOT_001" in html
    assert "<svg" in html

    json_data = json.loads(JSONReportRenderer().render(data))
    assert json_data["executive_summary"]["symbol"] == "ETHUSDT"
    assert len(json_data["visualizations"]) == 6


def test_report_section_registry() -> None:
    from typing import Any

    from athena.reporting import (
        AbstractReportSectionGenerator,
        EnhancedReportData,
        ReportSectionRegistry,
    )

    class CustomSectionGenerator(AbstractReportSectionGenerator):
        @property
        def section_name(self) -> str:
            return "custom_benchmark"

        def generate(self, data: EnhancedReportData) -> dict[str, Any]:
            return {"summary": f"Evaluated experiment {data.executive_summary.experiment_id}"}

    registry = ReportSectionRegistry()
    gen = CustomSectionGenerator()

    registry.register(gen)
    assert "custom_benchmark" in registry.list_sections()
    assert registry.get_generator("custom_benchmark") is gen

    sections = registry.generate_all_sections(
        EnhancedReportData(
            executive_summary={
                "experiment_id": "REGISTRY_TEST",
                "symbol": "BTC",
                "timeframe": "1m",
                "row_count": 100,
                "start_date": "2025-01-01",
                "end_date": "2025-01-02",
                "strategy_name": "Test",
                "strategy_params": {},
                "validation_method": "statistical",
                "execution_time_seconds": 0.1,
            },
            performance_metrics={
                "initial_capital": 100.0,
                "ending_equity": 110.0,
                "total_return": 0.1,
                "cagr": 0.1,
                "sharpe_ratio": 1.0,
                "sortino_ratio": 1.0,
                "calmar_ratio": 1.0,
                "profit_factor": 1.5,
                "win_rate": 0.6,
                "expectancy": 2.0,
                "max_drawdown": -0.05,
                "avg_drawdown": -0.02,
                "exposure_time_pct": 0.5,
                "total_trades": 10,
            },
            statistical_validation={
                "probabilistic_sharpe_ratio": 0.95,
                "deflated_sharpe_ratio": 0.95,
                "p_value": 0.05,
                "is_statistically_significant": True,
            },
            risk_analysis={
                "var_95": -0.02,
                "cvar_95": -0.03,
                "skewness": 0.1,
                "kurtosis": 3.0,
                "max_consecutive_wins": 3,
                "max_consecutive_losses": 2,
            },
            experiment_metadata={
                "git_commit_hash": "abc1234",
                "dataset_sha256": "def5678",
                "config_sha256": "ghi9012",
                "timestamp_utc": "2025-01-01T00:00:00Z",
                "python_version": "3.11.0",
                "athena_version": "2.0.0",
            },
        )
    )

    assert sections["custom_benchmark"]["summary"] == "Evaluated experiment REGISTRY_TEST"

    registry.unregister("custom_benchmark")
    assert "custom_benchmark" not in registry.list_sections()

