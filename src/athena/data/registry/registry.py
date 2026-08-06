"""Master Dataset Registry Engine for ATHENA v2.

Manages physical datasets/ directory hierarchy, version increments, and dataset_registry.yaml persistence.
"""

import shutil
from datetime import UTC, datetime
from pathlib import Path

import yaml

from athena.core.exceptions import DataIngestionError
from athena.data.metadata.metadata import DatasetMetadata
from athena.data.registry.models import DatasetRecord, DatasetRegistryModel


class DatasetRegistry:
    """Production Dataset Registry managing dataset_registry.yaml and folder structure."""

    def __init__(self, base_dir: Path | str = "datasets") -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.base_dir / "dataset_registry.yaml"
        self._registry = self._load_registry()

    def _load_registry(self) -> DatasetRegistryModel:
        """Load registry model from YAML file or initialize empty container."""
        if not self.registry_file.is_file():
            now_utc = datetime.now(tz=UTC).isoformat()
            model = DatasetRegistryModel(updated_at_utc=now_utc, datasets={})
            self._save_registry_to_disk(model)
            return model

        try:
            with open(self.registry_file, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}

            if not isinstance(data, dict) or "datasets" not in data:
                now_utc = datetime.now(tz=UTC).isoformat()
                return DatasetRegistryModel(updated_at_utc=now_utc, datasets={})

            datasets_map: dict[str, DatasetRecord] = {}
            raw_datasets = data.get("datasets", {})
            if isinstance(raw_datasets, dict):
                for d_id, d_data in raw_datasets.items():
                    if isinstance(d_data, dict):
                        datasets_map[d_id] = DatasetRecord.model_validate(d_data)

            return DatasetRegistryModel(
                version=str(data.get("version", "1.0")),
                updated_at_utc=str(data.get("updated_at_utc", datetime.now(tz=UTC).isoformat())),
                datasets=datasets_map,
            )
        except Exception as err:
            raise DataIngestionError(f"Failed to load dataset registry from {self.registry_file}: {err}") from err

    def _save_registry_to_disk(self, model: DatasetRegistryModel) -> None:
        """Persist registry model to YAML file on disk."""
        model.updated_at_utc = datetime.now(tz=UTC).isoformat()
        try:
            with open(self.registry_file, "w", encoding="utf-8") as f:
                yaml.safe_dump(model.to_dict(), f, sort_keys=False)
        except Exception as err:
            raise DataIngestionError(f"Failed to write dataset registry to {self.registry_file}: {err}") from err

    def get_dataset_dir(self, asset_class: str, symbol: str) -> Path:
        """Get or create target dataset directory structure: datasets/<asset>/<symbol>/."""
        path = self.base_dir / asset_class.lower() / symbol.upper()
        (path / "raw").mkdir(parents=True, exist_ok=True)
        (path / "processed").mkdir(parents=True, exist_ok=True)
        return path

    def register_dataset(
        self,
        raw_source_path: Path,
        parquet_source_path: Path,
        metadata: DatasetMetadata,
        symbol: str,
        asset_class: str,
        timeframe: str,
    ) -> DatasetRecord:
        """Register a new dataset version and copy raw/processed files into datasets/ folder structure."""
        symbol_clean = symbol.upper()
        asset_clean = asset_class.lower()
        tf_clean = timeframe.upper()

        dataset_dir = self.get_dataset_dir(asset_clean, symbol_clean)
        raw_dir = dataset_dir / "raw"
        processed_dir = dataset_dir / "processed"

        # Determine version
        existing_versions = [
            r for r in self._registry.datasets.values()
            if r.symbol == symbol_clean and r.timeframe == tf_clean
        ]
        version_num = len(existing_versions) + 1
        version_str = f"v{version_num}"
        metadata.import_version = version_str

        # Generate canonical dataset ID
        dataset_id = f"DS_{asset_clean.upper()}_{symbol_clean}_{tf_clean}_{version_str.upper()}"

        # Copy raw file
        dest_raw_filename = f"{symbol_clean}_{tf_clean}_{raw_source_path.name}"
        dest_raw_path = raw_dir / dest_raw_filename
        shutil.copy2(raw_source_path, dest_raw_path)

        # Copy processed Parquet file
        dest_parquet_filename = f"{symbol_clean}_{tf_clean}_{version_str}_{metadata.sha256_processed_parquet[:8]}.parquet"
        dest_parquet_path = processed_dir / dest_parquet_filename
        shutil.copy2(parquet_source_path, dest_parquet_path)

        # Write per-dataset metadata.yaml
        metadata_yaml_path = dataset_dir / "metadata.yaml"
        with open(metadata_yaml_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(metadata.to_dict(), f, sort_keys=False)

        now_utc = datetime.now(tz=UTC).isoformat()
        record = DatasetRecord(
            dataset_id=dataset_id,
            symbol=symbol_clean,
            asset_class=asset_clean,
            timeframe=tf_clean,
            current_version=version_str,
            health_score=metadata.health_score,
            health_status=metadata.health_status,
            raw_path=str(dest_raw_path.relative_to(self.base_dir)),
            parquet_path=str(dest_parquet_path.relative_to(self.base_dir)),
            raw_sha256=metadata.sha256_raw_csv,
            parquet_sha256=metadata.sha256_processed_parquet,
            metadata=metadata,
            created_at_utc=now_utc,
            tags=[f"asset:{asset_clean}", f"timeframe:{tf_clean}", f"status:{metadata.health_status}"],
        )

        self._registry.datasets[dataset_id] = record
        self._save_registry_to_disk(self._registry)
        return record

    def get(self, dataset_id: str) -> DatasetRecord:
        """Retrieve dataset record by ID."""
        if dataset_id not in self._registry.datasets:
            raise DataIngestionError(f"Dataset ID not found in registry: '{dataset_id}'", context={"dataset_id": dataset_id})
        return self._registry.datasets[dataset_id]

    def list_datasets(
        self,
        symbol: str | None = None,
        asset_class: str | None = None,
        min_health_score: float = 0.0,
    ) -> list[DatasetRecord]:
        """List registered datasets matching search criteria."""
        records = list(self._registry.datasets.values())
        if symbol:
            sym_clean = symbol.upper()
            records = [r for r in records if r.symbol == sym_clean]
        if asset_class:
            asset_clean = asset_class.lower()
            records = [r for r in records if r.asset_class == asset_clean]
        if min_health_score > 0.0:
            records = [r for r in records if r.health_score >= min_health_score]
        return records

    def verify_integrity(self, dataset_id: str) -> bool:
        """Verify checksums of dataset raw CSV and processed Parquet files on disk."""
        record = self.get(dataset_id)
        raw_full_path = self.base_dir / record.raw_path
        parquet_full_path = self.base_dir / record.parquet_path

        if not raw_full_path.is_file() or not parquet_full_path.is_file():
            return False

        from athena.data.metadata.metadata import MetadataGenerator
        raw_calc = MetadataGenerator.calculate_sha256(raw_full_path)
        parquet_calc = MetadataGenerator.calculate_sha256(parquet_full_path)

        return (raw_calc == record.raw_sha256) and (parquet_calc == record.parquet_sha256)
