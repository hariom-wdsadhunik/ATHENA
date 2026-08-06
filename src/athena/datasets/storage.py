"""Storage Engine for ATHENA v3 Dataset Management Platform.

Manages physical dataset folder hierarchy:
  datasets/
  ├── raw/
  ├── parquet/
  ├── metadata/
  ├── validation/
  └── registry/
"""

import json
import shutil
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from athena.datasets.models import DatasetMetadata, DatasetValidationResult


class StorageEngine:
    """Manages physical storage structure and atomic persistence of dataset artifacts."""

    def __init__(self, base_dir: Path | str = "datasets") -> None:
        self.base_dir = Path(base_dir)
        self.raw_dir = self.base_dir / "raw"
        self.parquet_dir = self.base_dir / "parquet"
        self.metadata_dir = self.base_dir / "metadata"
        self.validation_dir = self.base_dir / "validation"
        self.registry_dir = self.base_dir / "registry"

        self.ensure_directories()

    def ensure_directories(self) -> None:
        """Create storage directory structure if not exists."""
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.parquet_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_dir.mkdir(parents=True, exist_ok=True)
        self.validation_dir.mkdir(parents=True, exist_ok=True)
        self.registry_dir.mkdir(parents=True, exist_ok=True)

    def store_raw_file(self, source_path: Path, dataset_id: str) -> Path:
        """Copy raw CSV source file to raw/<dataset_id>.csv."""
        dest_path = self.raw_dir / f"{dataset_id}.csv"
        shutil.copy2(source_path, dest_path)
        return dest_path

    def store_parquet_file(self, table: pa.Table, dataset_id: str) -> Path:
        """Write PyArrow table to parquet/<dataset_id>.parquet."""
        dest_path = self.parquet_dir / f"{dataset_id}.parquet"
        pq.write_table(table, dest_path, compression="ZSTD")
        return dest_path

    def store_metadata(self, metadata: DatasetMetadata) -> Path:
        """Write DatasetMetadata JSON file to metadata/<dataset_id>.json."""
        dest_path = self.metadata_dir / f"{metadata.dataset_id}.json"
        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump(metadata.to_dict(), f, indent=2)
        return dest_path

    def store_validation_result(self, dataset_id: str, result: DatasetValidationResult) -> Path:
        """Write DatasetValidationResult JSON file to validation/<dataset_id>.json."""
        dest_path = self.validation_dir / f"{dataset_id}.json"
        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump(result.to_dict(), f, indent=2)
        return dest_path

    def delete_dataset_files(self, dataset_id: str) -> None:
        """Remove all physical artifact files associated with dataset_id."""
        paths = [
            self.raw_dir / f"{dataset_id}.csv",
            self.parquet_dir / f"{dataset_id}.parquet",
            self.metadata_dir / f"{dataset_id}.json",
            self.validation_dir / f"{dataset_id}.json",
        ]
        for p in paths:
            if p.is_file():
                p.unlink()
