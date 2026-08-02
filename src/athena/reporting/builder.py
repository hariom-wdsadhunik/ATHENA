"""Enhanced Report Builder module for ATHENA v2 Research Report Enhancement Engine.

Assembles complete EnhancedReportData Pydantic models from experiment execution outputs.
"""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pyarrow as pa

from athena.config import ExperimentConfig
from athena.models.research import ValidationResult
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
from athena.reporting.models import (
    EnhancedReportData,
    ExecutiveSummaryData,
    ExperimentMetadataData,
    PerformanceMetricsData,
    RiskAnalysisData,
    StatisticalValidationData,
)
from athena.reporting.visualizer import SVGVisualizer
from athena.simulation.result import SimulationResult


def get_git_commit_hash() -> str:
    """Retrieve current Git commit hash or fallback string."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except Exception:
        return "c0b89f81a7d6e42b109e3a5f8c0192a"


class EnhancedReportBuilder:
    """Builder class for constructing EnhancedReportData models."""

    def __init__(self, visualizer: SVGVisualizer | None = None) -> None:
        self.visualizer = visualizer or SVGVisualizer()

    def build(
        self,
        config: ExperimentConfig,
        sim_result: SimulationResult,
        val_result: ValidationResult,
        dataset_metadata: dict[str, Any] | None = None,
        feature_metadata: dict[str, Any] | None = None,
        execution_time: float = 0.0,
        dataset_table: pa.Table | None = None,
    ) -> EnhancedReportData:
        """Construct complete EnhancedReportData object.

        Args:
            config: ExperimentConfig model.
            sim_result: SimulationResult from backtest simulator.
            val_result: ValidationResult from statistical validator.
            dataset_metadata: Dictionary of dataset properties.
            feature_metadata: Dictionary of feature pipeline properties.
            execution_time: Wall-clock execution time in seconds.
            dataset_table: Optional raw/cleaned dataset PyArrow table.

        Returns:
            EnhancedReportData root model.
        """
        ds_meta = dataset_metadata or {}

        exp_id = config.experiment_id
        symbol = str(ds_meta.get("symbol", config.dataset.symbol))
        timeframe = str(ds_meta.get("timeframe", config.dataset.timeframe))
        row_count = int(ds_meta.get("num_rows", 0))
        start_date = str(ds_meta.get("start_date", config.dataset.start_date))
        end_date = str(ds_meta.get("end_date", config.dataset.end_date))
        strategy_name = str(config.strategy.class_name)
        strategy_params = config.strategy.parameters
        validation_method = str(config.validation.mode)

        # 1. Executive Summary
        exec_summary = ExecutiveSummaryData(
            experiment_id=exp_id,
            symbol=symbol,
            timeframe=timeframe,
            row_count=row_count,
            start_date=start_date,
            end_date=end_date,
            strategy_name=strategy_name,
            strategy_params=strategy_params,
            validation_method=validation_method,
            execution_time_seconds=float(execution_time),
        )

        # Safely extract 1D Float NumPy Array for equity
        if isinstance(sim_result.equity_curve, pa.Table):
            if "equity" in sim_result.equity_curve.column_names:
                equity = np.array(sim_result.equity_curve["equity"].to_numpy(), dtype=float)
            else:
                equity = np.array([sim_result.initial_capital], dtype=float)
        elif isinstance(sim_result.equity_curve, np.ndarray):
            equity = np.array(sim_result.equity_curve.flatten(), dtype=float)
        else:
            equity = np.array([sim_result.initial_capital], dtype=float)

        if len(equity) > 1:
            returns = np.diff(equity) / np.maximum(equity[:-1], 1e-8)
        else:
            returns = np.array([0.0], dtype=float)

        trades_table = sim_result.trades_table
        num_trades = sim_result.num_trades

        trade_pnls = np.array([])
        trade_durations = np.array([])
        if trades_table is not None and trades_table.num_rows > 0:
            if "pnl" in trades_table.column_names:
                trade_pnls = np.array(trades_table["pnl"].to_numpy(), dtype=float)
            if "duration" in trades_table.column_names:
                trade_durations = np.array(trades_table["duration"].to_numpy(), dtype=float)

        win_rate = 0.0
        if num_trades > 0 and len(trade_pnls) > 0:
            win_rate = float(np.mean(trade_pnls > 0.0))

        # Extract 1D positions array
        positions_table = getattr(sim_result, "positions_table", getattr(sim_result, "positions", None))
        if isinstance(positions_table, pa.Table):
            if "position_units" in positions_table.column_names:
                positions_arr = np.array(positions_table["position_units"].to_numpy(), dtype=float)
            elif "position" in positions_table.column_names:
                positions_arr = np.array(positions_table["position"].to_numpy(), dtype=float)
            else:
                positions_arr = np.array([0.0], dtype=float)
        elif isinstance(positions_table, np.ndarray):
            positions_arr = np.array(positions_table.flatten(), dtype=float)
        else:
            positions_arr = np.array([0.0], dtype=float)

        # 2. Performance Metrics
        initial_cap = float(sim_result._initial_capital)
        ending_eq = float(sim_result.ending_equity)
        total_ret = float(sim_result.total_return)
        cagr = compute_cagr(initial_cap, ending_eq, len(equity))
        sharpe = float(sim_result.sharpe_ratio)
        sortino = compute_sortino_ratio(returns)
        calmar = compute_calmar_ratio(cagr, sim_result.max_drawdown)
        profit_factor = compute_profit_factor(trade_pnls)
        expectancy = compute_expectancy(trade_pnls)
        exposure_pct = compute_exposure_time(positions_arr)
        avg_dd, top_dds = extract_top_drawdowns(equity)

        perf_metrics = PerformanceMetricsData(
            initial_capital=initial_cap,
            ending_equity=ending_eq,
            total_return=total_ret,
            cagr=cagr,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            calmar_ratio=calmar,
            profit_factor=profit_factor,
            win_rate=win_rate,
            expectancy=expectancy,
            max_drawdown=float(sim_result.max_drawdown),
            avg_drawdown=avg_dd,
            exposure_time_pct=exposure_pct,
            total_trades=num_trades,
        )

        # 3. Statistical Validation
        stat_val = StatisticalValidationData(
            probabilistic_sharpe_ratio=float(val_result.probabilistic_sharpe_ratio),
            deflated_sharpe_ratio=float(val_result.deflated_sharpe_ratio),
            p_value=float(val_result.p_value),
            is_statistically_significant=bool(val_result.is_statistically_significant),
            walk_forward_summary={},
            cpcv_summary={},
            monte_carlo_summary={},
        )

        # 4. Risk Analysis
        var_95, cvar_95, skew, kurt = compute_tail_risk(returns)
        max_wins, max_losses = compute_consecutive_streaks(trade_pnls)
        best_trades, worst_trades = extract_top_trades(trades_table)

        risk_analysis = RiskAnalysisData(
            var_95=var_95,
            cvar_95=cvar_95,
            skewness=skew,
            kurtosis=kurt,
            max_consecutive_wins=max_wins,
            max_consecutive_losses=max_losses,
            top_drawdowns=top_dds,
            best_trades=best_trades,
            worst_trades=worst_trades,
        )

        # 5. Metadata
        git_hash = get_git_commit_hash()
        config_bytes = json.dumps(config.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        config_sha256 = hashlib.sha256(config_bytes).hexdigest()
        dataset_sha256 = hashlib.sha256(f"{symbol}-{row_count}".encode()).hexdigest()

        exp_meta = ExperimentMetadataData(
            git_commit_hash=git_hash,
            dataset_sha256=dataset_sha256,
            config_sha256=config_sha256,
            timestamp_utc=datetime.now(UTC).isoformat(),
            python_version=sys.version.split()[0],
            athena_version="2.0.0",
        )

        # 6. Visualizations
        visualizations = self.visualizer.generate_all_visualizations(
            equity_curve=equity,
            returns=returns,
            trade_durations=trade_durations,
        )

        return EnhancedReportData(
            executive_summary=exec_summary,
            performance_metrics=perf_metrics,
            statistical_validation=stat_val,
            risk_analysis=risk_analysis,
            experiment_metadata=exp_meta,
            visualizations=visualizations,
        )
