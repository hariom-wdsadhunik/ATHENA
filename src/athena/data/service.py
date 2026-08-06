"""Master Data Management Service Interface for ATHENA v2.

Unified service orchestrating data importing, multi-rule validation, cleaning, health scoring,
metadata fingerprinting, Parquet conversion, and registry persistence.
"""

from pathlib import Path

import pyarrow as pa

from athena.core.exceptions import DataCleaningError, DataIngestionError
from athena.data.adapters import ADAPTER_REGISTRY, SourceConfig
from athena.data.cleaner import DataCleaner
from athena.data.converter import ParquetConverter
from athena.data.health import DatasetHealthCalculator
from athena.data.metadata import MetadataGenerator
from athena.data.registry import DatasetRecord, DatasetRegistry
from athena.data.validation import DatasetValidationReport, DataValidator


class DataManagementService:
    """Production Master Service Gateway for ATHENA Data Management Layer."""

    def __init__(
        self,
        registry_dir: Path | str = "datasets",
        spike_sigma_threshold: float = 10.0,
    ) -> None:
        self.registry = DatasetRegistry(base_dir=registry_dir)
        self.validator = DataValidator(spike_sigma_threshold=spike_sigma_threshold)
        self.cleaner = DataCleaner()
        self.health_calculator = DatasetHealthCalculator()
        self.metadata_generator = MetadataGenerator()
        self.converter = ParquetConverter()

    def import_dataset(
        self,
        source_path: Path | str,
        symbol: str,
        timeframe: str,
        asset_class: str,
        source_type: str = "mt5",
        broker: str = "MetaTrader 5",
        force_clean: bool = True,
    ) -> DatasetRecord:
        """Import raw CSV dataset, validate, clean, convert to Parquet, and persist in registry.

        Args:
            source_path: Path to raw source file.
            symbol: Target asset ticker string (e.g. "EURUSD").
            timeframe: Granularity timeframe string (e.g. "5m").
            asset_class: Category ("forex", "metals", "indices", "crypto").
            source_type: Source adapter key ("mt5", "tradingview", "binance").
            broker: Exporting broker name.
            force_clean: Impute missing null values if cleanable.

        Returns:
            Registered DatasetRecord entry.

        Raises:
            DataIngestionError: If file validation or ingestion fails critically.
        """
        path = Path(source_path).resolve()
        if not path.is_file():
            raise DataIngestionError(f"Raw source dataset file not found: {source_path}", context={"source_path": str(source_path)})

        # 1. Parse CSV via Source Adapter
        adapter = ADAPTER_REGISTRY.get(source_type)
        config = SourceConfig(
            source_type=source_type,
            symbol=symbol,
            timeframe=timeframe,
            asset_class=asset_class,
        )
        raw_table = adapter.parse_csv(path, config)

        # 2. Validate Dataset
        val_report = self.validator.validate(raw_table, symbol=symbol, timeframe=timeframe)

        if not val_report.is_valid:
            crit_msgs = [v.message for v in val_report.violations if v.severity == "CRITICAL"]
            raise DataIngestionError(
                f"Dataset import rejected due to {val_report.critical_violations_count} critical validation violations: {crit_msgs[:3]}",
                context={"violations": [v.model_dump() for v in val_report.violations]},
            )

        # 3. Clean Dataset
        if force_clean:
            try:
                table_to_save = self.cleaner.clean_ohlcv(raw_table, fill_method="forward")
            except DataCleaningError:
                table_to_save = raw_table
        else:
            table_to_save = raw_table

        # 4. Calculate Health Score
        health_score, health_status = self.health_calculator.calculate(val_report)

        # 5. Convert to Parquet Temporary File
        temp_parquet = path.parent / f".tmp_{path.stem}.parquet"
        self.converter.convert_table_to_parquet(table_to_save, temp_parquet)

        try:
            # 6. Generate Metadata
            metadata = self.metadata_generator.generate_metadata(
                table=table_to_save,
                raw_csv_path=path,
                parquet_path=temp_parquet,
                symbol=symbol,
                asset_class=asset_class,
                timeframe=timeframe,
                broker=broker,
                report=val_report,
                health_score=health_score,
                health_status=str(health_status),
            )

            # 7. Register in Registry
            record = self.registry.register_dataset(
                raw_source_path=path,
                parquet_source_path=temp_parquet,
                metadata=metadata,
                symbol=symbol,
                asset_class=asset_class,
                timeframe=timeframe,
            )
            return record
        finally:
            if temp_parquet.is_file():
                temp_parquet.unlink()

    def validate_dataset(
        self,
        source_path: Path | str,
        symbol: str = "UNKNOWN",
        timeframe: str = "5m",
        source_type: str = "mt5",
    ) -> DatasetValidationReport:
        """Validate raw dataset without modifying registry."""
        path = Path(source_path).resolve()
        adapter = ADAPTER_REGISTRY.get(source_type)
        config = SourceConfig(
            source_type=source_type,
            symbol=symbol,
            timeframe=timeframe,
            asset_class="unknown",
        )
        table = adapter.parse_csv(path, config)
        return self.validator.validate(table, symbol=symbol, timeframe=timeframe)

    def get_dataset(self, dataset_id: str) -> DatasetRecord:
        """Retrieve dataset record by ID."""
        return self.registry.get(dataset_id)

    def list_datasets(
        self,
        symbol: str | None = None,
        asset_class: str | None = None,
        min_health_score: float = 0.0,
    ) -> list[DatasetRecord]:
        """List registered dataset records."""
        return self.registry.list_datasets(
            symbol=symbol,
            asset_class=asset_class,
            min_health_score=min_health_score,
        )

    def verify_dataset_integrity(self, dataset_id: str) -> bool:
        """Verify checksums of registered raw CSV and processed Parquet files on disk."""
        return self.registry.verify_integrity(dataset_id)

    def convert_to_parquet(self, table: pa.Table, output_path: Path | str) -> Path:
        """Convert PyArrow table directly to Parquet file."""
        return self.converter.convert_table_to_parquet(table, Path(output_path))
