"""MetaTrader 5 CSV Data Adapter for ATHENA.

Parses MT5 tab-delimited or comma-delimited export CSV files into ATHENA PyArrow OHLCV tables.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pa_csv

from athena.core.exceptions import DataIngestionError
from athena.data.adapters.base import AbstractDataAdapter, SourceConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA


class MT5DataAdapter(AbstractDataAdapter):
    """Adapter for MetaTrader 5 CSV/TXT exported historical time-series."""

    def __init__(self) -> None:
        super().__init__(name="mt5")

    def parse_csv(self, source_path: Path, config: SourceConfig) -> pa.Table:
        """Parse MT5 CSV export into canonical PyArrow Table."""
        if not source_path.is_file():
            raise DataIngestionError(f"MT5 CSV file not found: {source_path}", context={"source_path": str(source_path)})

        try:
            # Read lines to inspect header format and delimiter
            with open(source_path, encoding=config.encoding, errors="replace") as f:
                first_line = f.readline()

            delimiter = "\t" if "\t" in first_line else ","

            # Read CSV table
            read_options = pa_csv.ReadOptions(encoding=config.encoding, autogenerate_column_names=False)
            parse_options = pa_csv.ParseOptions(delimiter=delimiter)
            raw_table = pa_csv.read_csv(source_path, read_options=read_options, parse_options=parse_options)

            return self._normalize_mt5_table(raw_table, config)
        except Exception as err:
            if isinstance(err, DataIngestionError):
                raise
            raise DataIngestionError(f"Failed to parse MT5 data file {source_path}: {err}", context={"source_path": str(source_path)}) from err

    def _normalize_mt5_table(self, table: pa.Table, config: SourceConfig) -> pa.Table:
        """Normalize raw PyArrow table columns into canonical ATHENA schema."""
        col_names = [c.upper().strip("<>").strip() for c in table.column_names]

        # Standard MT5 columns mapping
        date_col_idx = -1
        time_col_idx = -1
        datetime_col_idx = -1
        open_idx = -1
        high_idx = -1
        low_idx = -1
        close_idx = -1
        vol_idx = -1

        for i, name in enumerate(col_names):
            if name in ["DATE", "DATETIME", "TIME_STAMP", "TIMESTAMP"]:
                if name in ["DATETIME", "TIME_STAMP", "TIMESTAMP"]:
                    datetime_col_idx = i
                else:
                    date_col_idx = i
            elif name in ["TIME"]:
                time_col_idx = i
            elif name in ["OPEN"]:
                open_idx = i
            elif name in ["HIGH"]:
                high_idx = i
            elif name in ["LOW"]:
                low_idx = i
            elif name in ["CLOSE"]:
                close_idx = i
            elif name in ["TICKVOL", "VOL", "VOLUME", "REALVOL"] and vol_idx == -1:
                vol_idx = i

        num_rows = table.num_rows
        timestamps: list[datetime] = []

        if datetime_col_idx != -1:
            dt_str_list = table[datetime_col_idx].to_pylist()
            for item in dt_str_list:
                s = str(item).strip()
                dt = self._parse_datetime_string(s)
                timestamps.append(dt)
        elif date_col_idx != -1 and time_col_idx != -1:
            d_list = table[date_col_idx].to_pylist()
            t_list = table[time_col_idx].to_pylist()
            for d_val, t_val in zip(d_list, t_list, strict=False):
                s = f"{d_val} {t_val}".strip()
                dt = self._parse_datetime_string(s)
                timestamps.append(dt)
        else:
            raise DataIngestionError("MT5 dataset missing date/time columns.")

        if open_idx == -1 or high_idx == -1 or low_idx == -1 or close_idx == -1:
            raise DataIngestionError("MT5 dataset missing required OHLC columns.")

        opens = [float(x) for x in table[open_idx].to_pylist()]
        highs = [float(x) for x in table[high_idx].to_pylist()]
        lows = [float(x) for x in table[low_idx].to_pylist()]
        closes = [float(x) for x in table[close_idx].to_pylist()]

        if vol_idx != -1:
            volumes = [float(x) for x in table[vol_idx].to_pylist()]
        else:
            volumes = [0.0] * num_rows

        symbols = [config.symbol] * num_rows

        normalized_table = pa.Table.from_arrays(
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
        return normalized_table

    def _parse_datetime_string(self, dt_str: str) -> datetime:
        """Robust parser for MT5 datetime format variations."""
        dt_str = dt_str.replace(".", "-").replace("/", "-")
        # Supported format patterns
        patterns = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y%m%d %H:%M:%S",
            "%Y%m%d %H:%M",
        ]
        for fmt in patterns:
            try:
                dt = datetime.strptime(dt_str, fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                continue

        # Fallback regex split
        parts = re.split(r"[\s\-:]+", dt_str)
        if len(parts) >= 5:
            try:
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                hh, mm = int(parts[3]), int(parts[4])
                ss = int(parts[5]) if len(parts) >= 6 else 0
                return datetime(y, m, d, hh, mm, ss, tzinfo=UTC)
            except Exception:
                pass

        raise DataIngestionError(f"Could not parse MT5 datetime string: '{dt_str}'")
