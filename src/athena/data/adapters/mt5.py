"""MetaTrader 5 CSV Data Adapter for ATHENA.

Parses MT5 tab-delimited or comma-delimited export CSV files into ATHENA PyArrow OHLCV tables using SIMD PyArrow kernels.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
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

        if source_path.stat().st_size == 0:
            raise DataIngestionError(f"MT5 CSV file is empty (0 bytes): {source_path}", context={"source_path": str(source_path)})

        try:
            with open(source_path, encoding=config.encoding, errors="replace") as f:
                first_line = f.readline()

            delimiter = "\t" if "\t" in first_line else ","

            read_options = pa_csv.ReadOptions(encoding=config.encoding, autogenerate_column_names=False)
            parse_options = pa_csv.ParseOptions(delimiter=delimiter)
            raw_table = pa_csv.read_csv(source_path, read_options=read_options, parse_options=parse_options)

            return self._normalize_mt5_table(raw_table, config)
        except Exception as err:
            if isinstance(err, DataIngestionError):
                raise
            raise DataIngestionError(f"Failed to parse MT5 data file {source_path}: {err}", context={"source_path": str(source_path)}) from err

    def _normalize_mt5_table(self, table: pa.Table, config: SourceConfig) -> pa.Table:
        """Normalize raw PyArrow table columns into canonical ATHENA schema using vectorized kernels."""
        col_names = [c.upper().replace("\ufeff", "").strip("<>").strip() for c in table.column_names]

        date_col_idx = -1
        time_col_idx = -1
        datetime_col_idx = -1
        open_idx = -1
        high_idx = -1
        low_idx = -1
        close_idx = -1
        vol_idx = -1

        for i, name in enumerate(col_names):
            if name in ["DATETIME", "TIME_STAMP", "TIMESTAMP"]:
                datetime_col_idx = i
            elif name in ["DATE", "DATE_TIME"] or name.startswith("DATE"):
                date_col_idx = i
            elif name in ["TIME", "TIME_STAMP"] or name.startswith("TIME"):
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

        if open_idx == -1 or high_idx == -1 or low_idx == -1 or close_idx == -1:
            raise DataIngestionError("MT5 dataset missing required OHLC columns.")

        # Vectorized DateTime Parsing
        try:
            if datetime_col_idx != -1:
                dt_col = pc.cast(table[datetime_col_idx], pa.string())
                timestamps_pa = self._fast_parse_datetime_array(dt_col)
            elif date_col_idx != -1 and time_col_idx != -1:
                d_col = pc.cast(table[date_col_idx], pa.string())
                t_col = pc.cast(table[time_col_idx], pa.string())
                dt_str_col = pc.binary_join_element_wise(d_col, t_col, " ")
                timestamps_pa = self._fast_parse_datetime_array(dt_str_col)
            elif date_col_idx != -1:
                d_col = pc.cast(table[date_col_idx], pa.string())
                timestamps_pa = self._fast_parse_datetime_array(d_col)
            else:
                raise DataIngestionError("MT5 dataset missing date/time columns.")
        except Exception as err:
            raise DataIngestionError(f"Vectorized MT5 timestamp parsing failed: {err}") from err

        opens = pc.cast(table[open_idx], pa.float64())
        highs = pc.cast(table[high_idx], pa.float64())
        lows = pc.cast(table[low_idx], pa.float64())
        closes = pc.cast(table[close_idx], pa.float64())

        if vol_idx != -1:
            volumes = pc.cast(table[vol_idx], pa.float64())
        else:
            volumes = pa.array([0.0] * num_rows, type=pa.float64())

        symbols = pa.array([config.symbol] * num_rows, type=pa.string())

        normalized_table = pa.Table.from_arrays(
            [
                timestamps_pa,
                symbols,
                opens,
                highs,
                lows,
                closes,
                volumes,
            ],
            schema=OHLCV_PYARROW_SCHEMA,
        )
        return normalized_table

    def _fast_parse_datetime_array(self, str_col: pa.ChunkedArray | pa.Array) -> pa.Array | pa.ChunkedArray:
        """Fast vectorized datetime conversion using PyArrow compute strptime kernels."""
        str_clean = pc.replace_substring(str_col, ".", "-")
        str_clean = pc.replace_substring(str_clean, "/", "-")
        str_clean = pc.utf8_trim(str_clean, " \t\r\n")

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d",
            "%Y%m%d %H:%M:%S",
            "%Y%m%d %H:%M",
            "%Y%m%d",
        ]

        for fmt in formats:
            try:
                dt_arr = pc.strptime(str_clean, format=fmt, unit="ns")
                if pc.count(dt_arr).as_py() == len(str_clean):
                    return pc.assume_timezone(dt_arr, "UTC")
            except Exception:
                continue

        # Fallback python iteration
        dt_str_list = str_col.to_pylist()
        parsed: list[datetime] = []
        for s_val in dt_str_list:
            parsed.append(self._parse_datetime_string(str(s_val)))

        ts_pa = pa.array(parsed, type=pa.timestamp("ns", tz="UTC"))
        return ts_pa

    def _parse_datetime_string(self, dt_str: str) -> datetime:
        """Fallback parser for individual MT5 datetime format variations."""
        dt_str = dt_str.replace(".", "-").replace("/", "-").strip()
        patterns = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d",
            "%Y%m%d %H:%M:%S",
            "%Y%m%d %H:%M",
            "%Y%m%d",
        ]
        for fmt in patterns:
            try:
                dt = datetime.strptime(dt_str, fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                continue

        parts = re.split(r"[\s\-:]+", dt_str)
        if len(parts) >= 3:
            try:
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                hh = int(parts[3]) if len(parts) >= 4 else 0
                mm = int(parts[4]) if len(parts) >= 5 else 0
                ss = int(parts[5]) if len(parts) >= 6 else 0
                return datetime(y, m, d, hh, mm, ss, tzinfo=UTC)
            except Exception:
                pass

        raise DataIngestionError(f"Could not parse MT5 datetime string: '{dt_str}'")
