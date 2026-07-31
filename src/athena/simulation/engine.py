"""High-performance Backtest Simulation Engine for ATHENA v2.

Executes vectorized/event simulation of portfolio signals against market data,
applying market drag models and tracking account equity state.
"""

from datetime import datetime
import numpy as np
import pyarrow as pa

from athena.core.exceptions import SimulationError
from athena.core.types import TradeSide
from athena.data.schemas import OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema
from athena.simulation.drag import AbstractDragModel
from athena.simulation.result import SimulationResult
from athena.strategy.base import SignalDataFrame


class Simulator:
    """Vectorized/Event-driven backtest simulation engine."""

    def __init__(self, initial_capital: float = 100000.0) -> None:
        if initial_capital <= 0.0:
            raise SimulationError("Initial capital must be positive.")
        self.initial_capital = initial_capital

    def run_simulation(
        self,
        market_data: pa.Table,
        signals: SignalDataFrame,
        drag_model: AbstractDragModel,
    ) -> SimulationResult:
        """Run backtest simulation of target signals against market data.

        Args:
            market_data: PyArrow OHLCV market table.
            signals: Validated SignalDataFrame target allocations.
            drag_model: Fee and slippage calculation model.

        Returns:
            SimulationResult containing equity curve, trade log, and metrics.

        Raises:
            SimulationError: If market data and signals length mismatch or equity reaches zero.
        """

        validate_pyarrow_schema(market_data, OHLCV_PYARROW_SCHEMA)

        if market_data.num_rows != signals.num_rows:
            raise SimulationError(
                f"Row count mismatch between market data ({market_data.num_rows}) and signals ({signals.num_rows}).",
                context={"market_rows": market_data.num_rows, "signal_rows": signals.num_rows},
            )

        n = market_data.num_rows
        timestamps = market_data["timestamp"].to_pylist()
        symbols = market_data["symbol"].to_pylist()
        close_prices = market_data["close"].to_numpy()
        target_weights = signals.table["weight"].to_numpy()

        cash = float(self.initial_capital)
        current_position_units = 0.0

        equity_list: list[float] = []
        pos_units_list: list[float] = []
        pos_pnl_list: list[float] = []

        trade_ids: list[str] = []
        order_ids: list[str] = []
        trade_ts: list[datetime] = []
        trade_syms: list[str] = []
        trade_sides: list[str] = []
        trade_prices: list[float] = []
        trade_qty: list[float] = []
        trade_fees: list[float] = []
        trade_slips: list[float] = []

        trade_counter = 0

        for i in range(n):
            ts = timestamps[i]
            sym = symbols[i]
            price = float(close_prices[i])
            target_weight = float(target_weights[i])

            # Current portfolio equity at start of bar i
            current_equity = cash + (current_position_units * price)
            if current_equity <= 0.0:
                raise SimulationError("Portfolio experienced catastrophic loss: Account equity <= 0.0")

            # Target position in currency value
            target_position_value = current_equity * target_weight
            target_units = target_position_value / price if price > 0.0 else 0.0

            # Delta units to trade
            delta_units = target_units - current_position_units

            if abs(delta_units) > 1e-8:
                trade_counter += 1
                trade_id = f"trd_{trade_counter:06d}"
                order_id = f"ord_{trade_counter:06d}"
                side = TradeSide.BUY if delta_units > 0 else TradeSide.SELL
                qty = abs(delta_units)

                # Calculate drag
                fee, slippage = drag_model.calculate_drag(price, qty, side)

                # Effective execution price adjusting for slippage
                exec_price = price + slippage if side == TradeSide.BUY else price - slippage

                trade_notional = exec_price * qty
                if side == TradeSide.BUY:
                    cash -= (trade_notional + fee)
                    current_position_units += qty
                else:

                    cash += (trade_notional - fee)
                    current_position_units -= qty

                trade_ids.append(trade_id)
                order_ids.append(order_id)
                trade_ts.append(ts)
                trade_syms.append(sym)
                trade_sides.append(side.value)
                trade_prices.append(exec_price)
                trade_qty.append(qty)
                trade_fees.append(fee)
                trade_slips.append(slippage)

            # End of bar equity evaluation
            end_equity = cash + (current_position_units * price)
            equity_list.append(end_equity)
            pos_units_list.append(current_position_units)
            pos_pnl_list.append(end_equity - self.initial_capital)

        # Construct PyArrow output tables
        equity_table = pa.Table.from_arrays(
            [
                market_data["timestamp"],
                market_data["symbol"],
                pa.array(equity_list, type=pa.float64()),
                pa.array(pos_pnl_list, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "equity", "pnl"],
        )

        position_table = pa.Table.from_arrays(
            [
                market_data["timestamp"],
                market_data["symbol"],
                pa.array(pos_units_list, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "position_units"],
        )

        trade_table = pa.Table.from_arrays(
            [
                pa.array(trade_ids, type=pa.string()),
                pa.array(order_ids, type=pa.string()),
                pa.array(trade_ts, type=pa.timestamp("ns", tz="UTC")),
                pa.array(trade_syms, type=pa.string()),
                pa.array(trade_sides, type=pa.string()),
                pa.array(trade_prices, type=pa.float64()),
                pa.array(trade_qty, type=pa.float64()),
                pa.array(trade_fees, type=pa.float64()),
                pa.array(trade_slips, type=pa.float64()),
            ],
            names=["trade_id", "order_id", "timestamp", "symbol", "side", "price", "quantity", "fee", "slippage"],
        )

        return SimulationResult(
            equity_table=equity_table,
            trade_table=trade_table,
            position_table=position_table,
            initial_capital=self.initial_capital,
        )
