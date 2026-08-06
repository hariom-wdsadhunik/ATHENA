"""CSV to Parquet Converter Engine for ATHENA v2.

Converts validated PyArrow tables into compressed Parquet datasets on disk.
"""

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from athena.core.exceptions import DataIngestionError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema


class ParquetConverter:
    """Production Parquet Converter Engine."""

    def __init__(self, compression: str = "ZSTD", compression_level: int = 7) -> None:
        self.compression = compression
        self.compression_level = compression_level

    def convert_table_to_parquet(self, table: pa.Table, output_path: Path) -> Path:
        """Write PyArrow table to Parquet file on disk.

        Args:
            table: Input PyArrow OHLCV table.
            output_path: Target Parquet destination file path.

        Returns:
            Path to generated Parquet file.

        Raises:
            DataIngestionError: If write fails or schema invalid.
        """
        validate_pyarrow_schema(table, OHLCV_PYARROW_SCHEMA)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            pq.write_table(
                table,
                output_path,
                compression=self.compression,
                compression_level=self.compression_level,
                use_dictionary=True,
                write_statistics=True,
            )
            return output_path
        except Exception as err:
            raise DataIngestionError(f"Failed to write Parquet dataset to {output_path}: {err}", context={"output_path": str(output_path)}) from err
