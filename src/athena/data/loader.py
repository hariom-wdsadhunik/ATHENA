"""Data Loader for ATHENA v2.

Ingests raw market time-series (Parquet / CSV) into PyArrow tables with strict
schema enforcement and temporal boundary slicing.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pa_csv
import pyarrow.parquet as pq

from athena.core.exceptions import DataIngestionError, DateRangeBoundsError, SchemaMismatchError
from athena.core.types import Symbol
from athena.data.schemas import OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema


class DataLoader:
    """Ingests raw market data from disk into immutable PyArrow tables."""

    def load_ohlcv(
        self,
        source_uri: str | Path,
        symbol: Symbol,
        start_date: datetime,
        end_date: datetime,
    ) -> pa.Table:
        """Ingest raw OHLCV market data from a Parquet or CSV file.

        Args:
            source_uri: Path to raw data file (.parquet or .csv).
            symbol: Target ticker symbol to filter.
            start_date: UTC start timestamp (inclusive).
            end_date: UTC end timestamp (inclusive).

        Returns:
            PyArrow Table containing sliced and schema-validated OHLCV data.

        Raises:
            DataIngestionError: If file read fails.
            SchemaMismatchError: If table columns do not match OHLCV_PYARROW_SCHEMA.
            DateRangeBoundsError: If no rows fall within the requested date range.
        """
        path = Path(source_uri)
        if not path.is_file():
            raise DataIngestionError(f"Data source file does not exist: {source_uri}", context={"source_uri": str(source_uri)})

        try:
            if path.suffix.lower() == ".parquet":
                table = pq.read_table(path)
            elif path.suffix.lower() == ".csv":
                table = pa_csv.read_csv(path)
            else:
                raise DataIngestionError(f"Unsupported file format: {path.suffix}", context={"source_uri": str(source_uri)})
        except Exception as err:
            if isinstance(err, DataIngestionError):
                raise
            raise DataIngestionError(f"Failed to read data file {source_uri}: {err}", context={"source_uri": str(source_uri)}) from err

        return self.filter_and_validate(table, symbol, start_date, end_date)

    def filter_and_validate(
        self,
        table: pa.Table,
        symbol: Symbol,
        start_date: datetime,
        end_date: datetime,
    ) -> pa.Table:
        """Validate schema, filter by symbol and date range.

        Args:
            table: Input PyArrow table.
            symbol: Target asset ticker.
            start_date: Start UTC timestamp.
            end_date: End UTC timestamp.

        Returns:
            Filtered PyArrow table.
        """

        validate_pyarrow_schema(table, OHLCV_PYARROW_SCHEMA)

        # Ensure datetime bounds are UTC timezone-aware timestamps
        if start_date.tzinfo is None:
            start_date = start_date.replace(tzinfo=timezone.utc)
        if end_date.tzinfo is None:
            end_date = end_date.replace(tzinfo=timezone.utc)

        # Symbol filtering if symbol column contains multiple symbols
        if "symbol" in table.column_names:
            symbol_mask = pc.equal(table["symbol"], symbol)
            table = table.filter(symbol_mask)

        # Date range slicing
        ts_col = table["timestamp"]
        start_pa = pa.scalar(start_date, type=ts_col.type)
        end_pa = pa.scalar(end_date, type=ts_col.type)

        mask = pc.and_(
            pc.greater_equal(ts_col, start_pa),
            pc.less_equal(ts_col, end_pa),
        )
        filtered_table = table.filter(mask)

        if filtered_table.num_rows == 0:
            raise DateRangeBoundsError(
                f"No records found for {symbol} between {start_date} and {end_date}",
                context={"symbol": symbol, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            )

        # Sort by timestamp ascending
        sort_indices = pc.sort_indices(filtered_table["timestamp"])
        return filtered_table.take(sort_indices)
