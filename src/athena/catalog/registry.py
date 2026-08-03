"""Experiment Registry for ATHENA v2 Research Catalog.

Manages persistent indexing, metadata registration, SHA256 lookup, and lifecycle tracking
across hundreds or thousands of quantitative experiments.
"""

import json
from pathlib import Path

from athena.catalog.models import ExperimentRecord
from athena.core.exceptions import AthenaError


class CatalogError(AthenaError):
    """Exception raised when catalog operations encounter errors."""

    pass


class ExperimentRegistry:
    """Persistent registry for indexing and retrieving experiment records."""

    def __init__(self, registry_file: str | Path = "artifacts/catalog/registry.json") -> None:
        self.registry_file = Path(registry_file)
        self._records: dict[str, ExperimentRecord] = {}
        self._sha256_index: dict[str, str] = {}  # config_sha256 -> experiment_id
        self.load()

    def register(self, record: ExperimentRecord) -> None:
        """Register a completed experiment record.

        Args:
            record: ExperimentRecord instance.
        """
        self._records[record.experiment_id] = record
        if record.config_sha256:
            self._sha256_index[record.config_sha256] = record.experiment_id

    def get(self, experiment_id: str) -> ExperimentRecord | None:
        """Retrieve experiment record by ID."""
        return self._records.get(experiment_id)

    def get_by_config_sha256(self, config_sha256: str) -> ExperimentRecord | None:
        """Retrieve experiment record by configuration SHA256 checksum."""
        exp_id = self._sha256_index.get(config_sha256)
        if exp_id:
            return self.get(exp_id)
        return None

    def list_records(self) -> list[ExperimentRecord]:
        """Return list of all registered experiment records."""
        return list(self._records.values())

    def count(self) -> int:
        """Return total count of registered experiments."""
        return len(self._records)

    def clear(self) -> None:
        """Clear all in-memory records and index."""
        self._records.clear()
        self._sha256_index.clear()

    def save(self) -> None:
        """Persist registry records to disk in structured JSON format."""
        try:
            self.registry_file.parent.mkdir(parents=True, exist_ok=True)
            serializable_data = [rec.model_dump(mode="json") for rec in self._records.values()]
            with open(self.registry_file, "w", encoding="utf-8") as f:
                json.dump(serializable_data, f, indent=2)
        except Exception as err:
            raise CatalogError(f"Failed to save registry to {self.registry_file}: {err}") from err

    def load(self) -> None:
        """Load registered experiment records from disk if registry file exists."""
        if not self.registry_file.exists():
            return
        try:
            with open(self.registry_file, encoding="utf-8") as f:
                raw_data = json.load(f)
            self.clear()
            for item in raw_data:
                rec = ExperimentRecord.model_validate(item)
                self.register(rec)
        except Exception as err:
            raise CatalogError(f"Failed to load registry from {self.registry_file}: {err}") from err
