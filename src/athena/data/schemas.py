"""PyArrow schemas and table validators for ATHENA v2 data layer.

Defines standardized PyArrow schemas for OHLCV bars and tick data time-series.
"""

import pyarrow as pa

from athena.core.exceptions import SchemaMismatchError

# Standard OHLCV Columnar Schema
OHLCV_PYARROW_SCHEMA = pa.schema([
    ("timestamp", pa.timestamp("ns", tz="UTC")),
    ("symbol", pa.string()),
    ("open", pa.float64()),
    ("high", pa.float64()),
    ("low", pa.float64()),
    ("close", pa.float64()),
    ("volume", pa.float64()),
])

# Standard Tick Data Schema
TICK_PYARROW_SCHEMA = pa.schema([
    ("timestamp", pa.timestamp("ns", tz="UTC")),
    ("symbol", pa.string()),
    ("price", pa.float64()),
    ("size", pa.float64()),
    ("side", pa.string()),
])


def validate_pyarrow_schema(table: pa.Table, expected_schema: pa.Schema) -> None:
    """Validate that a PyArrow table contains expected columns and compatible data types.

    Args:
        table: Input PyArrow table.
        expected_schema: Target reference PyArrow schema.

    Raises:
        SchemaMismatchError: If required columns or data types do not match.
    """
    missing_fields = []
    type_mismatches = []

    for field in expected_schema:
        if field.name not in table.column_names:
            missing_fields.append(field.name)
        else:
            actual_type = table.field(field.name).type
            # Allow flexible timestamp units as long as it's a timestamp
            if pa.types.is_timestamp(field.type) and pa.types.is_timestamp(actual_type):
                continue
            if actual_type != field.type:
                type_mismatches.append(f"{field.name}: expected {field.type}, got {actual_type}")

    if missing_fields or type_mismatches:
        err_msg = []
        if missing_fields:
            err_msg.append(f"Missing columns: {missing_fields}")
        if type_mismatches:
            err_msg.append(f"Type mismatches: {type_mismatches}")
        raise SchemaMismatchError(
            f"PyArrow schema validation failed: {'; '.join(err_msg)}",
            context={"missing": missing_fields, "mismatches": type_mismatches},
        )
