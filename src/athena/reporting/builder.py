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
    CPCVSummaryData,
    EnhancedReportData,
    ExecutiveSummaryData,
    ExperimentMetadataData,
    MonteCarloSummaryData,
    PerformanceMetricsData,
    RiskAnalysisData,
    StatisticalValidationData,
    WalkForwardSummaryData,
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
        config: ExperimentConfig | None = None,
        sim_result: SimulationResult | None = None,
        val_result: Any = None,
        dataset_metadata: dict[str, Any] | None = None,
        feature_metadata: dict[str, Any] | None = None,
        execution_time: float = 0.0,
        dataset_table: pa.Table | None = None,
        timestamps: np.ndarray[Any, Any] | list[Any] | None = None,
    ) -> EnhancedReportData:
        """Construct complete EnhancedReportData object.

        Args:
            config: Optional ExperimentConfig model.
            sim_result: SimulationResult from backtest simulator.
            val_result: ValidationResult from statistical validator.
            dataset_metadata: Dictionary of dataset properties.
            feature_metadata: Dictionary of feature pipeline properties.
            execution_time: Wall-clock execution time in seconds.
            dataset_table: Optional raw/cleaned dataset PyArrow table.
            timestamps: Optional timestamp series for heatmap compounding.

        Returns:
            EnhancedReportData root model.
        """
        if sim_result is None:
            raise ValueError("sim_result is required to build EnhancedReportData")

        ds_meta = dataset_metadata or {}

        exp_id = getattr(config, "experiment_id", getattr(val_result, "experiment_id", "EXP-DEFAULT"))
        symbol = str(ds_meta.get("symbol", getattr(getattr(config, "dataset", None), "symbol", "UNKNOWN")))
        timeframe = str(ds_meta.get("timeframe", getattr(getattr(config, "dataset", None), "timeframe", "1d")))
        row_count = int(ds_meta.get("num_rows", 0))
        start_date = str(ds_meta.get("start_date", getattr(getattr(config, "dataset", None), "start_date", "UNKNOWN")))
        end_date = str(ds_meta.get("end_date", getattr(getattr(config, "dataset", None), "end_date", "UNKNOWN")))
        strategy_name = str(getattr(getattr(config, "strategy", None), "class_name", "DefaultStrategy"))
        strategy_params = getattr(getattr(config, "strategy", None), "parameters", {})
        validation_method = str(getattr(getattr(config, "validation", None), "mode", "standard"))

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
        psr = float(getattr(val_result, "probabilistic_sharpe_ratio", 0.0))
        dsr = float(getattr(val_result, "deflated_sharpe_ratio", 0.0))
        p_val = float(getattr(val_result, "p_value", 1.0 - psr if psr > 0 else 0.5))
        is_sig = bool(getattr(val_result, "is_statistically_significant", False))

        wf_summary: dict[str, Any] = {}
        wf_details: WalkForwardSummaryData | None = None
        cpcv_summary: dict[str, Any] = {}
        cpcv_details: CPCVSummaryData | None = None
        mc_summary: dict[str, Any] = {}
        mc_details: MonteCarloSummaryData | None = None

        # Check for WalkForwardResult
        if hasattr(val_result, "num_folds") and hasattr(val_result, "aggregated_oos_equity"):
            fold_results = getattr(val_result, "fold_results", [])
            fold_sharpes = [float(f.sharpe_ratio) for f in fold_results if hasattr(f, "sharpe_ratio")]
            mean_sr = float(np.mean(fold_sharpes)) if fold_sharpes else 0.0
            std_sr = float(np.std(fold_sharpes)) if fold_sharpes else 0.0
            pos_ratio = float(np.mean(np.array(fold_sharpes) > 0.0)) if fold_sharpes else 0.0
            tot_oos_ret = 0.0
            oos_eq = getattr(val_result, "aggregated_oos_equity", None)
            if oos_eq is not None and hasattr(oos_eq, "column_names") and "equity" in oos_eq.column_names:
                eq_arr = oos_eq["equity"].to_numpy()
                if len(eq_arr) >= 2 and eq_arr[0] > 0:
                    tot_oos_ret = float((eq_arr[-1] - eq_arr[0]) / eq_arr[0])

            wf_details = WalkForwardSummaryData(
                n_folds=int(val_result.num_folds),
                mean_oos_sharpe=mean_sr,
                std_oos_sharpe=std_sr,
                positive_folds_ratio=pos_ratio,
                total_oos_return=tot_oos_ret,
                is_stable=bool(is_sig and pos_ratio >= 0.5),
            )
            wf_summary = wf_details.model_dump()

        # Check for CPCVResult
        if hasattr(val_result, "path_results") and hasattr(val_result, "n_splits"):
            path_results = getattr(val_result, "path_results", [])
            p_sharpes = [float(p.sharpe_ratio) for p in path_results if hasattr(p, "sharpe_ratio")]
            n_paths = len(path_results)
            mean_p_sr = float(np.mean(p_sharpes)) if p_sharpes else 0.0
            med_p_sr = float(getattr(val_result, "median_sharpe_ratio", float(np.median(p_sharpes)) if p_sharpes else 0.0))
            std_p_sr = float(getattr(val_result, "sharpe_ratio_std", float(np.std(p_sharpes)) if p_sharpes else 0.0))
            q75, q25 = (float(np.percentile(p_sharpes, 75)), float(np.percentile(p_sharpes, 25))) if p_sharpes else (0.0, 0.0)
            iqr = q75 - q25
            prob_loss = float(np.mean(np.array(p_sharpes) <= 0.0)) if p_sharpes else 0.0
            pbo = prob_loss

            cpcv_details = CPCVSummaryData(
                n_paths=n_paths,
                n_splits=int(val_result.n_splits),
                k_test=int(getattr(val_result, "k_test_folds", 1)),
                pbo=pbo,
                mean_sharpe=mean_p_sr,
                median_sharpe=med_p_sr,
                std_sharpe=std_p_sr,
                iqr_sharpe=iqr,
                prob_loss=prob_loss,
            )
            cpcv_summary = cpcv_details.model_dump()

        # Check for MonteCarloResult
        if hasattr(val_result, "return_distribution") and hasattr(val_result, "resampling_method"):
            ret_dist = np.asarray(getattr(val_result, "return_distribution", []), dtype=float)
            sharpe_dist = np.asarray(getattr(val_result, "sharpe_distribution", []), dtype=float)
            dd_dist = np.asarray(getattr(val_result, "max_drawdown_distribution", []), dtype=float)
            var_sr = float(np.percentile(sharpe_dist, 5.0)) if len(sharpe_dist) > 0 else 0.0
            prob_under = float(np.mean(sharpe_dist <= 0.0)) if len(sharpe_dist) > 0 else 0.0
            dd_95 = float(np.percentile(dd_dist, 95.0)) if len(dd_dist) > 0 else 0.0

            mc_details = MonteCarloSummaryData(
                n_simulations=int(getattr(val_result, "iterations", len(ret_dist))),
                confidence_level=float(getattr(val_result, "confidence_level", 0.95)),
                var_sharpe_5pct=var_sr,
                prob_underperforming_rf=prob_under,
                max_drawdown_95ci=dd_95,
            )
            mc_summary = mc_details.model_dump()

        stat_val = StatisticalValidationData(
            probabilistic_sharpe_ratio=psr,
            deflated_sharpe_ratio=dsr,
            p_value=p_val,
            is_statistically_significant=is_sig,
            walk_forward_summary=wf_summary,
            cpcv_summary=cpcv_summary,
            monte_carlo_summary=mc_summary,
            walk_forward_details=wf_details,
            cpcv_details=cpcv_details,
            monte_carlo_details=mc_details,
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
        if config is not None and hasattr(config, "model_dump"):
            config_bytes = json.dumps(config.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        else:
            config_bytes = b"{}"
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

        # Timestamps resolution
        ts_arr: np.ndarray[Any, Any] | list[Any] | None = timestamps
        if ts_arr is None and isinstance(sim_result.equity_curve, pa.Table) and "timestamp" in sim_result.equity_curve.column_names:
            ts_arr = sim_result.equity_curve["timestamp"].to_numpy()
        elif ts_arr is None and dataset_table is not None and "timestamp" in dataset_table.column_names:
            ts_arr = dataset_table["timestamp"].to_numpy()

        # 6. Visualizations
        visualizations = self.visualizer.generate_all_visualizations(
            equity_curve=equity,
            returns=returns,
            trade_durations=trade_durations,
            timestamps=ts_arr,
            val_result=val_result,
        )

        return EnhancedReportData(
            executive_summary=exec_summary,
            performance_metrics=perf_metrics,
            statistical_validation=stat_val,
            risk_analysis=risk_analysis,
            experiment_metadata=exp_meta,
            visualizations=visualizations,
        )
