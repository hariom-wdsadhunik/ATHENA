"""Simulation Result container for ATHENA v2.

Encapsulates equity curve, executed trade log, portfolio position history, and summary performance metrics.
"""

from typing import Any

import numpy as np
import pyarrow as pa


class SimulationResult:
    """Immutable container wrapping backtest simulation outputs and performance metrics."""

    def __init__(
        self,
        equity_table: pa.Table,
        trade_table: pa.Table,
        position_table: pa.Table,
        initial_capital: float,
    ) -> None:
        self._equity_table = equity_table
        self._trade_table = trade_table
        self._position_table = position_table
        self._initial_capital = initial_capital
        self._calculate_summary_metrics()

    def _calculate_summary_metrics(self) -> None:
        """Calculate fundamental summary performance metrics."""
        equity = self._equity_table["equity"].to_numpy()
        if len(equity) == 0:
            self._total_return = 0.0
            self._sharpe_ratio = 0.0
            self._max_drawdown = 0.0
            return

        self._ending_equity = float(equity[-1])
        self._total_return = float((self._ending_equity - self._initial_capital) / self._initial_capital)

        # Calculate returns
        returns = np.diff(equity) / equity[:-1]
        if len(returns) > 1 and np.std(returns) > 1e-12:
            self._sharpe_ratio = float(np.mean(returns) / np.std(returns, ddof=1) * np.sqrt(252 * 1440))  # Annualized
        else:
            self._sharpe_ratio = 0.0

        # Maximum Drawdown calculation
        peak = np.maximum.accumulate(equity)
        drawdown = (equity - peak) / peak
        self._max_drawdown = float(np.min(drawdown))

    @property
    def equity_table(self) -> pa.Table:
        """Return PyArrow table containing equity curve time-series."""
        return self._equity_table

    @property
    def trade_table(self) -> pa.Table:
        """Return PyArrow table containing executed trade log."""
        return self._trade_table

    @property
    def position_table(self) -> pa.Table:
        """Return PyArrow table containing portfolio position history."""
        return self._position_table

    @property
    def total_return(self) -> float:
        """Return total strategy return fraction."""
        return self._total_return

    @property
    def sharpe_ratio(self) -> float:
        """Return annualized Sharpe ratio estimate."""
        return self._sharpe_ratio

    @property
    def max_drawdown(self) -> float:
        """Return maximum drawdown fraction (negative value)."""
        return self._max_drawdown

    @property
    def num_trades(self) -> int:
        """Return total count of executed trades."""
        return self._trade_table.num_rows

    def to_dict(self) -> dict[str, Any]:
        """Convert simulation summary to dictionary."""
        return {
            "initial_capital": self._initial_capital,
            "ending_equity": getattr(self, "_ending_equity", self._initial_capital),
            "total_return": self.total_return,
            "sharpe_ratio": self.sharpe_ratio,
            "max_drawdown": self.max_drawdown,
            "num_trades": self.num_trades,
        }
