"""Dataset Service Facade for ATHENA v3 Dataset Management Platform.

Orchestrates full dataset ingestion pipeline:
  Import CSV -> Validate -> Fingerprint -> Convert -> Store -> Register -> Return DatasetMetadata
"""

from datetime import UTC, datetime
from pathlib import Path

from athena.core.exceptions import DataIngestionError, DatasetUnavailableError
from athena.datasets.converter import DatasetConverter
from athena.datasets.fingerprint import FingerprintEngine
from athena.datasets.models import (
    CorpusCellStatus,
    CorpusManifest,
    DatasetAvailabilityStatus,
    DatasetMetadata,
    DatasetValidationResult,
)
from athena.datasets.registry import DatasetRegistryV3
from athena.datasets.storage import StorageEngine
from athena.datasets.validator import DatasetValidator


class DatasetService:
    """Master facade unifying dataset import, validation, fingerprinting, storage, and catalog registration."""

    def __init__(self, base_dir: Path | str = "datasets") -> None:
        self.base_dir = Path(base_dir)
        self.storage = StorageEngine(base_dir=self.base_dir)
        self.registry = DatasetRegistryV3(registry_dir=self.storage.registry_dir)
        self.validator = DatasetValidator()
        self.converter = DatasetConverter()
        self.counter_file = self.storage.registry_dir / "counter.json"

    def import_dataset(
        self,
        source_path: Path | str,
        symbol: str,
        timeframe: str,
        asset_class: str = "forex",
        broker: str = "MetaTrader 5",
        timezone: str = "UTC",
        tags: list[str] | None = None,
        notes: str = "",
    ) -> DatasetMetadata:
        """Import raw CSV market dataset through complete pipeline."""
        src_path = Path(source_path)
        if not src_path.is_file():
            raise DataIngestionError(f"Raw source CSV dataset file not found: {src_path}", context={"source_path": str(src_path)})

        if src_path.stat().st_size == 0:
            raise DataIngestionError(
                f"Raw source CSV dataset file is empty (0 bytes): {src_path}",
                context={"source_path": str(src_path), "symbol": symbol, "timeframe": timeframe},
            )

        # 1. Convert CSV to PyArrow Table
        table = self.converter.csv_to_table(source_path=src_path, symbol=symbol, timeframe=timeframe, broker=broker)

        # 2. Validate Data Quality
        validation_result: DatasetValidationResult = self.validator.validate(table, timeframe=timeframe)

        # 3. Fingerprint Raw File & Generate Dataset ID
        sha256_hash = FingerprintEngine.compute_sha256(src_path)
        dataset_id = FingerprintEngine.generate_dataset_id(self.counter_file)

        # 4. Storage Persistence
        raw_dest = self.storage.store_raw_file(src_path, dataset_id)
        parquet_dest = self.storage.store_parquet_file(table, dataset_id)

        # Timestamps
        ts_col = table["timestamp"]
        start_ts = str(ts_col[0].as_py()) if table.num_rows > 0 else datetime.now(tz=UTC).isoformat()
        end_ts = str(ts_col[-1].as_py()) if table.num_rows > 0 else datetime.now(tz=UTC).isoformat()
        imported_at = datetime.now(tz=UTC).isoformat()

        sym_clean = symbol.upper().strip()
        tf_clean = timeframe.lower().strip()
        dataset_name = f"{sym_clean}_{tf_clean.upper()}_{dataset_id}"

        metadata = DatasetMetadata(
            dataset_id=dataset_id,
            dataset_name=dataset_name,
            asset_class=asset_class.lower().strip(),
            symbol=sym_clean,
            timeframe=tf_clean,
            broker=broker,
            timezone=timezone,
            source_file=str(raw_dest.relative_to(self.base_dir)),
            parquet_file=str(parquet_dest.relative_to(self.base_dir)),
            sha256=sha256_hash,
            rows=table.num_rows,
            columns=list(table.column_names),
            start_timestamp=start_ts,
            end_timestamp=end_ts,
            imported_at=imported_at,
            validation_score=validation_result.health_score,
            tags=tags or [asset_class, symbol, timeframe],
            notes=notes,
            status=DatasetAvailabilityStatus.AVAILABLE,
            research_eligible=True,
        )

        # 5. Store Metadata & Validation Artifacts
        self.storage.store_metadata(metadata)
        self.storage.store_validation_result(dataset_id, validation_result)

        # 6. Register in Catalog
        self.registry.register_dataset(metadata, validation_result)

        return metadata

    def get_dataset(self, dataset_id: str) -> DatasetMetadata | None:
        """Retrieve dataset metadata by ID."""
        return self.registry.get_dataset(dataset_id)

    def list_datasets(
        self, symbol: str | None = None, asset_class: str | None = None
    ) -> list[DatasetMetadata]:
        """List registered datasets with optional filtering."""
        return self.registry.list_datasets(symbol=symbol, asset_class=asset_class)

    def delete_dataset(self, dataset_id: str) -> bool:
        """Delete dataset record and its physical storage files."""
        deleted_reg = self.registry.delete_dataset(dataset_id)
        self.storage.delete_dataset_files(dataset_id)
        return deleted_reg

    def get_corpus_manifest(self) -> CorpusManifest:
        """Retrieve the authoritative 24-cell Target Quantitative Research Corpus Manifest."""
        return self.registry.get_corpus_manifest()

    def get_corpus_cell(self, symbol: str, timeframe: str) -> CorpusCellStatus | None:
        """Retrieve corpus status for a specific symbol and timeframe combination."""
        return self.registry.get_corpus_cell(symbol=symbol, timeframe=timeframe)

    def validate_for_research(self, dataset_id: str) -> DatasetMetadata:
        """Validate that a dataset is registered, available, research-eligible, and physically intact.

        Raises:
            DatasetUnavailableError: If the dataset is unavailable, missing, 0-byte, or not research-eligible.
        """
        clean_id = dataset_id.strip()
        meta = self.get_dataset(clean_id)

        if not meta:
            # Check if this query corresponds to an unavailable or missing target corpus cell
            cell = self.registry.get_corpus_cell_by_query(clean_id)
            if cell is not None and not cell.research_eligible:
                raise DatasetUnavailableError(
                    f"Dataset for {cell.symbol} {cell.timeframe} is unavailable: {cell.reason}.",
                    context={
                        "dataset_id": clean_id,
                        "symbol": cell.symbol,
                        "timeframe": cell.timeframe,
                        "status": cell.status.value,
                        "reason": cell.reason or "UNAVAILABLE",
                        "remediation": "Obtain valid, non-zero MT5 historical export and import via DatasetService.",
                    },
                )
            raise DatasetUnavailableError(
                f"Dataset '{clean_id}' not found in registry catalog.",
                context={
                    "dataset_id": clean_id,
                    "status": DatasetAvailabilityStatus.MISSING.value,
                    "reason": "DATASET_NOT_REGISTERED",
                    "remediation": "Verify dataset ID or import valid dataset before initiating research execution.",
                },
            )

        if not meta.research_eligible or meta.status != DatasetAvailabilityStatus.AVAILABLE:
            raise DatasetUnavailableError(
                f"Dataset '{clean_id}' ({meta.symbol} {meta.timeframe}) is marked as {meta.status.value} and is not eligible for research.",
                context={
                    "dataset_id": clean_id,
                    "symbol": meta.symbol,
                    "timeframe": meta.timeframe,
                    "status": meta.status.value,
                    "reason": "NOT_RESEARCH_ELIGIBLE",
                    "remediation": "Ensure dataset satisfies quality validation requirements before initiating research.",
                },
            )

        parquet_path = self.storage.base_dir / meta.parquet_file
        if not parquet_path.is_file() or parquet_path.stat().st_size == 0:
            raise DatasetUnavailableError(
                f"Dataset '{clean_id}' Parquet storage file is missing or empty (0 bytes): {parquet_path}.",
                context={
                    "dataset_id": clean_id,
                    "symbol": meta.symbol,
                    "timeframe": meta.timeframe,
                    "status": DatasetAvailabilityStatus.CORRUPT.value,
                    "reason": "STORAGE_FILE_EMPTY_OR_MISSING",
                    "remediation": "Re-convert and re-import raw source file.",
                },
            )

        return meta
