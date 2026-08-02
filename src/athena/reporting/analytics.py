"""Quantitative analytics module for ATHENA v2 Research Report Enhancement Engine.

Provides pure functional calculations for CAGR, Sortino Ratio, Calmar Ratio, Profit Factor,
Expectancy, Exposure %, Consecutive Streaks, Tail Risk (VaR 95%, CVaR 95%, Skewness, Kurtosis),
Drawdown Details, and Trade Rankings.
"""

from typing import Any

import numpy as np
import pyarrow as pa
import scipy.stats as stats

from athena.reporting.models import DrawdownDetails, TradeDetails


def compute_cagr(
    initial_capital: float,
    ending_equity: float,
    num_periods: int,
    periods_per_year: float = 252.0,
) -> float:
    """Compute Compound Annual Growth Rate (CAGR).

    Args:
        initial_capital: Starting equity.
        ending_equity: Final equity.
        num_periods: Total bar periods.
        periods_per_year: Annualization scale factor (default 252.0 daily bars).

    Returns:
        Annualized growth rate float ratio.
    """
    if initial_capital <= 0.0 or ending_equity <= 0.0 or num_periods <= 0:
        return 0.0
    years = max(1.0 / periods_per_year, num_periods / periods_per_year)
    return float((ending_equity / initial_capital) ** (1.0 / years) - 1.0)


def compute_sortino_ratio(
    returns: np.ndarray[Any, Any],
    target_return: float = 0.0,
    periods_per_year: float = 252.0,
) -> float:
    """Compute Annualized Sortino Ratio.

    Args:
        returns: Period return percentage float array.
        target_return: Minimum acceptable return (default 0.0).
        periods_per_year: Annualization scale factor.

    Returns:
        Annualized Sortino ratio.
    """
    if len(returns) == 0:
        return 0.0
    excess_returns = returns - target_return
    downside_returns = excess_returns[excess_returns < 0.0]
    if len(downside_returns) == 0:
        return 0.0
    downside_std = float(np.sqrt(np.mean(downside_returns**2)))
    if downside_std == 0.0:
        return 0.0
    mean_excess = float(np.mean(excess_returns))
    return float((mean_excess / downside_std) * np.sqrt(periods_per_year))


def compute_calmar_ratio(cagr: float, max_drawdown: float) -> float:
    """Compute Calmar Ratio (CAGR / Max Drawdown).

    Args:
        cagr: Annualized return.
        max_drawdown: Maximum drawdown (positive magnitude float).

    Returns:
        Calmar ratio.
    """
    abs_dd = abs(max_drawdown)
    if abs_dd == 0.0:
        return 0.0
    return float(cagr / abs_dd)


def compute_profit_factor(pnls: np.ndarray[Any, Any]) -> float:
    """Compute Profit Factor (Gross Profits / Gross Losses).

    Args:
        pnls: Trade PnL array.

    Returns:
        Profit Factor float ratio.
    """
    if len(pnls) == 0:
        return 0.0
    wins = pnls[pnls > 0.0]
    losses = pnls[pnls < 0.0]
    gross_profit = float(np.sum(wins)) if len(wins) > 0 else 0.0
    gross_loss = float(abs(np.sum(losses))) if len(losses) > 0 else 0.0
    if gross_loss == 0.0:
        return float(gross_profit) if gross_profit > 0.0 else 0.0
    return float(gross_profit / gross_loss)


def compute_expectancy(pnls: np.ndarray[Any, Any]) -> float:
    """Compute Expected Trade Value (Expectancy).

    Args:
        pnls: Trade PnL array.

    Returns:
        Average PnL per trade.
    """
    if len(pnls) == 0:
        return 0.0
    return float(np.mean(pnls))


def compute_exposure_time(signals_or_positions: np.ndarray[Any, Any]) -> float:
    """Compute Exposure Time Percentage.

    Args:
        signals_or_positions: Array of period signals/positions.

    Returns:
        Percentage of time active (0.0 to 1.0).
    """
    if len(signals_or_positions) == 0:
        return 0.0
    active = np.sum(np.abs(signals_or_positions) > 0.0)
    return float(active / len(signals_or_positions))


def compute_consecutive_streaks(pnls: np.ndarray[Any, Any]) -> tuple[int, int]:
    """Compute Maximum Consecutive Winning and Losing Streaks.

    Args:
        pnls: Trade PnL array.

    Returns:
        Tuple of (max_consecutive_wins, max_consecutive_losses).
    """
    if len(pnls) == 0:
        return 0, 0
    max_wins = 0
    max_losses = 0
    curr_wins = 0
    curr_losses = 0

    for pnl in pnls:
        if pnl > 0.0:
            curr_wins += 1
            curr_losses = 0
            if curr_wins > max_wins:
                max_wins = curr_wins
        elif pnl < 0.0:
            curr_losses += 1
            curr_wins = 0
            if curr_losses > max_losses:
                max_losses = curr_losses
        else:
            curr_wins = 0
            curr_losses = 0

    return max_wins, max_losses


def compute_tail_risk(returns: np.ndarray[Any, Any]) -> tuple[float, float, float, float]:
    """Compute Tail Risk Statistics: VaR 95%, CVaR 95%, Skewness, Kurtosis.

    Args:
        returns: Period returns array.

    Returns:
        Tuple of (var_95, cvar_95, skewness, kurtosis).
    """
    if len(returns) < 2:
        return 0.0, 0.0, 0.0, 0.0

    # Historical Value at Risk (95th percentile loss)
    var_95 = float(-np.percentile(returns, 5.0))

    # Conditional VaR (Expected Shortfall)
    tail_losses = returns[returns <= -var_95]
    cvar_95 = float(-np.mean(tail_losses)) if len(tail_losses) > 0 else var_95

    skew = float(stats.skew(returns))
    kurt = float(stats.kurtosis(returns))

    return var_95, cvar_95, skew, kurt


def extract_top_drawdowns(
    equity: np.ndarray[Any, Any],
    timestamps: list[str] | None = None,
    top_n: int = 5,
) -> tuple[float, list[DrawdownDetails]]:
    """Extract Average Drawdown Depth and Top N Drawdown Events.

    Args:
        equity: Portfolio equity curve numpy array.
        timestamps: List of timestamp strings corresponding to equity curve.
        top_n: Number of deepest drawdowns to extract.

    Returns:
        Tuple of (avg_drawdown_depth, list of DrawdownDetails).
    """
    if len(equity) == 0:
        return 0.0, []

    ts_list = timestamps if timestamps and len(timestamps) == len(equity) else [f"T+{i}" for i in range(len(equity))]

    running_max = np.maximum.accumulate(equity)
    drawdowns = (equity - running_max) / np.maximum(running_max, 1e-8)

    avg_dd = float(abs(np.mean(drawdowns)))

    # Find distinct drawdown episodes
    events: list[dict[str, Any]] = []
    in_dd = False
    peak_idx = 0
    valley_idx = 0
    max_depth = 0.0

    for i in range(len(equity)):
        if equity[i] < running_max[i]:
            if not in_dd:
                in_dd = True
                peak_idx = i - 1 if i > 0 else 0
                valley_idx = i
                max_depth = abs(drawdowns[i])
            else:
                dd = abs(drawdowns[i])
                if dd > max_depth:
                    max_depth = dd
                    valley_idx = i
        else:
            if in_dd:
                in_dd = False
                recovery_idx = i
                events.append({
                    "depth": max_depth,
                    "duration": recovery_idx - peak_idx,
                    "start": ts_list[peak_idx],
                    "peak": ts_list[peak_idx],
                    "valley": ts_list[valley_idx],
                    "recovery": ts_list[recovery_idx],
                })
                max_depth = 0.0

    # If still in drawdown at end of series
    if in_dd:
        events.append({
            "depth": max_depth,
            "duration": len(equity) - 1 - peak_idx,
            "start": ts_list[peak_idx],
            "peak": ts_list[peak_idx],
            "valley": ts_list[valley_idx],
            "recovery": "Ongoing",
        })

    # Sort by depth descending
    events.sort(key=lambda x: x["depth"], reverse=True)
    top_events = events[:top_n]

    results: list[DrawdownDetails] = []
    for rank, ev in enumerate(top_events, start=1):
        results.append(
            DrawdownDetails(
                rank=rank,
                depth=float(ev["depth"]),
                duration_periods=int(ev["duration"]),
                start_date=str(ev["start"]),
                peak_date=str(ev["peak"]),
                valley_date=str(ev["valley"]),
                recovery_date=str(ev["recovery"]),
            )
        )

    return avg_dd, results


def extract_top_trades(
    trades_table: pa.Table | None,
    top_n: int = 5,
) -> tuple[list[TradeDetails], list[TradeDetails]]:
    """Extract Best N and Worst N Trades.

    Args:
        trades_table: PyArrow trades table from SimulationResult.
        top_n: Number of best/worst trades to extract.

    Returns:
        Tuple of (best_trades, worst_trades).
    """
    if trades_table is None or trades_table.num_rows == 0:
        return [], []

    col_names = trades_table.column_names
    num_rows = trades_table.num_rows

    pnls = trades_table["pnl"].to_numpy() if "pnl" in col_names else np.zeros(num_rows)
    entry_times = trades_table["entry_time"].to_numpy() if "entry_time" in col_names else [f"T+{i}" for i in range(num_rows)]
    exit_times = trades_table["exit_time"].to_numpy() if "exit_time" in col_names else [f"T+{i+1}" for i in range(num_rows)]
    durations = trades_table["duration"].to_numpy() if "duration" in col_names else np.ones(num_rows, dtype=int)
    returns = trades_table["return_pct"].to_numpy() if "return_pct" in col_names else pnls / 10000.0

    all_trades: list[TradeDetails] = []
    for i in range(num_rows):
        all_trades.append(
            TradeDetails(
                trade_id=i + 1,
                entry_time=str(entry_times[i]),
                exit_time=str(exit_times[i]),
                pnl=float(pnls[i]),
                return_pct=float(returns[i]),
                duration_periods=int(durations[i]),
            )
        )

    sorted_trades = sorted(all_trades, key=lambda t: t.pnl, reverse=True)
    best_trades = sorted_trades[:top_n]
    worst_trades = sorted(all_trades, key=lambda t: t.pnl)[:top_n]

    return best_trades, worst_trades
