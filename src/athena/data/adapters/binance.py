"""Binance Klines CSV Data Adapter for ATHENA.

Parses Binance historical kline CSV files into ATHENA PyArrow OHLCV tables.
"""

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pa_csv

from athena.core.exceptions import DataIngestionError
from athena.data.adapters.base import AbstractDataAdapter, SourceConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA


class BinanceAdapter(AbstractDataAdapter):
    """Adapter for Binance Klines CSV exported historical time-series."""

    def __init__(self) -> None:
        super().__init__(name="binance")

    def parse_csv(self, source_path: Path, config: SourceConfig) -> pa.Table:
        """Parse Binance CSV export into canonical PyArrow Table."""
        if not source_path.is_file():
            raise DataIngestionError(f"Binance CSV file not found: {source_path}", context={"source_path": str(source_path)})

        try:
            # Check if header is present
            with open(source_path, encoding=config.encoding) as f:
                first_line = f.readline()

            has_header = "open" in first_line.lower() or "open_time" in first_line.lower()

            read_options = pa_csv.ReadOptions(
                encoding=config.encoding,
                autogenerate_column_names=not has_header,
            )
            raw_table = pa_csv.read_csv(source_path, read_options=read_options)
            return self._normalize_binance_table(raw_table, config, has_header=has_header)
        except Exception as err:
            if isinstance(err, DataIngestionError):
                raise
            raise DataIngestionError(f"Failed to parse Binance data file {source_path}: {err}", context={"source_path": str(source_path)}) from err

    def _normalize_binance_table(self, table: pa.Table, config: SourceConfig, has_header: bool) -> pa.Table:
        """Normalize Binance klines: open_time, open, high, low, close, volume."""
        num_rows = table.num_rows

        if not has_header:
            # Standard Binance headerless format:
            # 0: open_time, 1: open, 2: high, 3: low, 4: close, 5: volume
            time_col = table[0].to_pylist()
            open_col = table[1].to_pylist()
            high_col = table[2].to_pylist()
            low_col = table[3].to_pylist()
            close_col = table[4].to_pylist()
            vol_col = table[5].to_pylist()
        else:
            col_names = [c.lower().strip() for c in table.column_names]
            time_idx = col_names.index("open_time") if "open_time" in col_names else 0
            open_idx = col_names.index("open") if "open" in col_names else 1
            high_idx = col_names.index("high") if "high" in col_names else 2
            low_idx = col_names.index("low") if "low" in col_names else 3
            close_idx = col_names.index("close") if "close" in col_names else 4
            vol_idx = col_names.index("volume") if "volume" in col_names else 5

            time_col = table[time_idx].to_pylist()
            open_col = table[open_idx].to_pylist()
            high_col = table[high_idx].to_pylist()
            low_col = table[low_idx].to_pylist()
            close_col = table[close_idx].to_pylist()
            vol_col = table[vol_idx].to_pylist()

        timestamps: list[datetime] = []
        for t_val in time_col:
            ts_sec = float(t_val)
            if ts_sec > 1e11:
                ts_sec /= 1000.0
            timestamps.append(datetime.fromtimestamp(ts_sec, tz=UTC))

        opens = [float(x) for x in open_col]
        highs = [float(x) for x in high_col]
        lows = [float(x) for x in low_col]
        closes = [float(x) for x in close_col]
        volumes = [float(x) for x in vol_col]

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
