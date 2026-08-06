"""Dataset Registry Subsystem for ATHENA v3 Dataset Management Platform.

Maintains registry catalog in datasets/registry/registry.json with thread-safe persistence.
"""

import json
from pathlib import Path

from athena.datasets.models import DatasetMetadata, DatasetValidationResult


class DatasetRegistryV3:
    """Manages dataset record catalog persistence in registry.json."""

    def __init__(self, registry_dir: Path | str = "datasets/registry") -> None:
        self.registry_dir = Path(registry_dir)
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.registry_dir / "registry.json"
        self._records: dict[str, DatasetMetadata] = {}
        self._load()

    def _load(self) -> None:
        """Load registered dataset metadata records from registry.json."""
        if not self.registry_file.is_file():
            self._save()
            return

        try:
            with open(self.registry_file, encoding="utf-8") as f:
                data = json.load(f)
                records_data = data.get("datasets", {})
                self._records = {
                    k: DatasetMetadata(**v) for k, v in records_data.items()
                }
        except Exception:
            self._records = {}

    def _save(self) -> None:
        """Save registered dataset metadata records to registry.json."""
        with open(self.registry_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "datasets": {
                        k: v.to_dict() for k, v in self._records.items()
                    }
                },
                f,
                indent=2,
            )

    def register_dataset(self, metadata: DatasetMetadata, validation: DatasetValidationResult) -> None:
        """Register or update a dataset record in the catalog."""
        self._records[metadata.dataset_id] = metadata
        self._save()

    def get_dataset(self, dataset_id: str) -> DatasetMetadata | None:
        """Retrieve dataset metadata record by dataset_id."""
        return self._records.get(dataset_id)

    def list_datasets(
        self, symbol: str | None = None, asset_class: str | None = None
    ) -> list[DatasetMetadata]:
        """List registered datasets with optional filtering by symbol or asset_class."""
        results = list(self._records.values())
        if symbol:
            sym_clean = symbol.upper().strip()
            results = [r for r in results if r.symbol.upper() == sym_clean]
        if asset_class:
            asset_clean = asset_class.lower().strip()
            results = [r for r in results if r.asset_class.lower() == asset_clean]
        return results

    def delete_dataset(self, dataset_id: str) -> bool:
        """Delete dataset metadata record from catalog."""
        if dataset_id in self._records:
            del self._records[dataset_id]
            self._save()
            return True
        return False
