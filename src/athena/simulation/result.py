"""Simulation Result container for ATHENA v2."""

from dataclasses import dataclass
from typing import Any, cast

import numpy as np
import pyarrow as pa


@dataclass(frozen=True)
class SimulationResult:
    """Immutable backtest simulation execution result."""

    equity_curve: pa.Table
    trades_table: pa.Table
    positions_table: pa.Table
    initial_capital: float

    def __init__(
        self,
        equity_curve: pa.Table | None = None,
        trades_table: pa.Table | None = None,
        positions_table: pa.Table | None = None,
        initial_capital: float = 100000.0,
        equity_table: pa.Table | None = None,
        trade_table: pa.Table | None = None,
        position_table: pa.Table | None = None,
    ) -> None:
        eq = equity_curve if equity_curve is not None else equity_table
        tr = trades_table if trades_table is not None else trade_table
        pos = positions_table if positions_table is not None else position_table

        if eq is None or tr is None or pos is None:
            raise ValueError("SimulationResult requires equity, trade, and position tables.")

        object.__setattr__(self, "equity_curve", eq)
        object.__setattr__(self, "trades_table", tr)
        object.__setattr__(self, "positions_table", pos)
        object.__setattr__(self, "initial_capital", float(initial_capital))

    @property
    def equity_table(self) -> pa.Table:
        """Alias for equity_curve table."""
        return self.equity_curve

    @property
    def trade_table(self) -> pa.Table:
        """Alias for trades_table."""
        return self.trades_table

    @property
    def position_table(self) -> pa.Table:
        """Alias for positions_table."""
        return self.positions_table

    @property
    def _initial_capital(self) -> float:
        """Alias for initial_capital for legacy reporting backward compatibility."""
        return self.initial_capital

    @property
    def ending_equity(self) -> float:
        """Return final account portfolio equity value."""
        if self.equity_curve.num_rows == 0:
            return self.initial_capital
        last_val = self.equity_curve["equity"][-1].as_py()
        return float(last_val)

    @property
    def total_return(self) -> float:
        """Return total strategy return percentage."""
        if self.initial_capital <= 0:
            return 0.0
        return (self.ending_equity - self.initial_capital) / self.initial_capital

    @property
    def num_trades(self) -> int:
        """Return total number of executed trades during simulation."""
        return cast(int, self.trades_table.num_rows)

    @property
    def sharpe_ratio(self) -> float:
        """Compute annualized Sharpe ratio of equity curve returns."""
        if self.equity_curve.num_rows < 2:
            return 0.0
        eq_arr = self.equity_curve["equity"].to_numpy()
        returns = np.diff(eq_arr) / eq_arr[:-1]
        std = np.std(returns, ddof=1)
        if std <= 1e-12:
            return 0.0
        return float(np.mean(returns) / std * np.sqrt(252))

    @property
    def max_drawdown(self) -> float:
        """Compute peak-to-trough maximum drawdown of equity curve."""
        if self.equity_curve.num_rows == 0:
            return 0.0
        eq_arr = self.equity_curve["equity"].to_numpy()
        peak = np.maximum.accumulate(eq_arr)
        drawdown = (eq_arr - peak) / peak
        return float(np.min(drawdown))

    def to_dict(self) -> dict[str, Any]:
        """Serialize simulation results to dictionary summary."""
        return {
            "initial_capital": self.initial_capital,
            "ending_equity": self.ending_equity,
            "total_return": self.total_return,
            "num_trades": self.num_trades,
            "sharpe_ratio": self.sharpe_ratio,
            "max_drawdown": self.max_drawdown,
        }
