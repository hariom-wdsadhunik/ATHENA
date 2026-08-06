"""Dataset Converter Engine for ATHENA v3 Dataset Management Platform.

Ingests raw market CSV files into standardized PyArrow OHLCV schema tables and converts them to ZSTD compressed Parquet files.
"""

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from athena.data.adapters.base import SourceConfig
from athena.data.adapters.registry import ADAPTER_REGISTRY
from athena.data.converter.converter import ParquetConverter


class DatasetConverter:
    """Ingests raw CSV files and writes ZSTD compressed Parquet files."""

    def __init__(self) -> None:
        self._parquet_converter = ParquetConverter()

    def csv_to_table(self, source_path: Path, symbol: str, timeframe: str, broker: str = "MT5") -> pa.Table:
        """Parse raw CSV file into PyArrow Table using source adapter."""
        adapter = ADAPTER_REGISTRY.get("mt5")
        config = SourceConfig(source_type="mt5", symbol=symbol, timeframe=timeframe, asset_class="forex")
        table = adapter.parse_csv(source_path, config)
        return table

    def convert_table_to_parquet(self, table: pa.Table, output_path: Path, compression: str = "ZSTD") -> Path:
        """Convert PyArrow Table to compressed Parquet file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, output_path, compression=compression)
        return output_path
