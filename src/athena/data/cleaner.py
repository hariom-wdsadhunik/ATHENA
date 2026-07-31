"""Data Cleaner for ATHENA v2.

Sanitizes, validates price boundaries, checks monotonic timestamps, and imputes
missing bars without mutating source data tables.
"""

import pyarrow as pa
import pyarrow.compute as pc

from athena.core.exceptions import DataCleaningError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema


class DataCleaner:
    """Sanitizes raw PyArrow OHLCV time-series tables."""

    def clean_ohlcv(self, table: pa.Table, fill_method: str = "forward") -> pa.Table:
        """Sanitize OHLCV time-series table.

        Args:
            table: Input PyArrow table.
            fill_method: Imputation strategy for missing/null values ("forward", "zero_volume").

        Returns:
            Cleaned, continuous PyArrow Table.

        Raises:
            DataCleaningError: If non-positive prices, non-monotonic timestamps, or invalid bounds are found.
        """

        validate_pyarrow_schema(table, OHLCV_PYARROW_SCHEMA)

        if table.num_rows == 0:
            raise DataCleaningError("Cannot clean empty table with 0 rows.")

        # 1. Monotonic Timestamp Verification
        if table.num_rows > 1:
            ts_array = table["timestamp"]
            diffs = pc.subtract(ts_array[1:], ts_array[:-1])
            zero_duration = pa.scalar(0, type=diffs.type)
            non_positive = pc.less_equal(diffs, zero_duration)
            if pc.any(non_positive).as_py():
                raise DataCleaningError("Non-monotonic or duplicate timestamps detected in market data.")

        # 2. Positive Price Checks
        for col_name in ["open", "high", "low", "close"]:
            col_data = table[col_name]
            min_val = pc.min(col_data).as_py()
            if min_val is not None and min_val <= 0.0:
                raise DataCleaningError(f"Non-positive price found in column '{col_name}': {min_val}")

        # 3. High >= max(open, close) and Low <= min(open, close) Checks
        max_op_cl = pc.max_element_wise(table["open"], table["close"])
        min_op_cl = pc.min_element_wise(table["open"], table["close"])

        high_invalid = pc.less(table["high"], max_op_cl)
        low_invalid = pc.greater(table["low"], min_op_cl)

        if pc.any(high_invalid).as_py():
            raise DataCleaningError("High price violation: high < max(open, close) found in bars.")
        if pc.any(low_invalid).as_py():
            raise DataCleaningError("Low price violation: low > min(open, close) found in bars.")

        # 4. Handle Null / Missing Values
        if fill_method == "forward":
            cleaned_columns = []
            for field in table.schema:
                col = table[field.name]
                if col.null_count > 0:
                    if field.name in ["open", "high", "low", "close"]:
                        # Forward fill null prices
                        col = pc.fill_null_forward(col)
                    elif field.name == "volume":
                        # Zero fill volume
                        col = pc.fill_null(col, 0.0)
                cleaned_columns.append(col)
            return pa.Table.from_arrays(cleaned_columns, schema=table.schema)

        return table
