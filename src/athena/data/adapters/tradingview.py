"""TradingView CSV Data Adapter for ATHENA.

Parses TradingView export CSV files into ATHENA PyArrow OHLCV tables.
"""

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pa_csv

from athena.core.exceptions import DataIngestionError
from athena.data.adapters.base import AbstractDataAdapter, SourceConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA


class TradingViewAdapter(AbstractDataAdapter):
    """Adapter for TradingView CSV exported historical time-series."""

    def __init__(self) -> None:
        super().__init__(name="tradingview")

    def parse_csv(self, source_path: Path, config: SourceConfig) -> pa.Table:
        """Parse TradingView CSV export into canonical PyArrow Table."""
        if not source_path.is_file():
            raise DataIngestionError(f"TradingView CSV file not found: {source_path}", context={"source_path": str(source_path)})

        try:
            read_options = pa_csv.ReadOptions(encoding=config.encoding)
            raw_table = pa_csv.read_csv(source_path, read_options=read_options)
            return self._normalize_tradingview_table(raw_table, config)
        except Exception as err:
            if isinstance(err, DataIngestionError):
                raise
            raise DataIngestionError(f"Failed to parse TradingView data file {source_path}: {err}", context={"source_path": str(source_path)}) from err

    def _normalize_tradingview_table(self, table: pa.Table, config: SourceConfig) -> pa.Table:
        """Normalize TradingView columns: time, open, high, low, close, Volume."""
        col_names = [c.lower().strip() for c in table.column_names]

        time_idx = -1
        open_idx = -1
        high_idx = -1
        low_idx = -1
        close_idx = -1
        vol_idx = -1

        for i, name in enumerate(col_names):
            if name in ["time", "timestamp", "datetime", "date"]:
                time_idx = i
            elif name == "open":
                open_idx = i
            elif name == "high":
                high_idx = i
            elif name == "low":
                low_idx = i
            elif name == "close":
                close_idx = i
            elif name in ["volume", "vol"]:
                vol_idx = i

        if time_idx == -1 or open_idx == -1 or high_idx == -1 or low_idx == -1 or close_idx == -1:
            raise DataIngestionError("TradingView CSV missing required time or OHLC columns.")

        num_rows = table.num_rows
        timestamps: list[datetime] = []
        raw_times = table[time_idx].to_pylist()

        for t_val in raw_times:
            if isinstance(t_val, int | float):
                # Epoch timestamp (seconds or ms)
                ts_sec = float(t_val)
                if ts_sec > 1e11:
                    ts_sec /= 1000.0
                timestamps.append(datetime.fromtimestamp(ts_sec, tz=UTC))
            else:
                s = str(t_val).strip().replace("T", " ").replace("Z", "")
                try:
                    dt = datetime.fromisoformat(s).replace(tzinfo=UTC)
                except ValueError:
                    dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
                timestamps.append(dt)

        opens = [float(x) for x in table[open_idx].to_pylist()]
        highs = [float(x) for x in table[high_idx].to_pylist()]
        lows = [float(x) for x in table[low_idx].to_pylist()]
        closes = [float(x) for x in table[close_idx].to_pylist()]
        volumes = [float(x) for x in table[vol_idx].to_pylist()] if vol_idx != -1 else [0.0] * num_rows

        symbols = [config.symbol] * num_rows

        return pa.Table.from_arrays(
            [
                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                pa.array(symbols, type=pa.string()),
                pa.array(opens, type=pa.float64()),
                pa.array(highs, type=pa.float64()),
                pa.array(lows, type=pa.float64()),
                pa.array(closes, type=pa.float64()),
                pa.array(volumes, type=pa.float64()),
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )
