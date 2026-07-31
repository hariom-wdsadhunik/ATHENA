"""Storage Repository for ATHENA v2.

Persists and retrieves experiment artifacts and PyArrow tables with cryptographic SHA-256 integrity verification.
"""

import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from athena.core.exceptions import StorageError
from athena.core.metadata import compute_sha256_dict


class StorageRepository:
    """Persists experiment artifacts and PyArrow datasets with cryptographic integrity verification."""

    def save_artifact(
        self,
        experiment_id: str,
        config_dict: dict[str, Any],
        metrics_dict: dict[str, Any],
        base_dir: str | Path,
    ) -> str:
        """Save experiment artifact files and return cryptographic SHA-256 digest.

        Args:
            experiment_id: Unique experiment identifier.
            config_dict: Experiment configuration dictionary.
            metrics_dict: Summary performance and validation metrics dictionary.
            base_dir: Destination base directory path.

        Returns:
            SHA-256 hex digest string of the saved artifact dictionary.

        Raises:
            StorageError: If directory creation or file writing fails.
        """
        exp_dir = Path(base_dir) / experiment_id
        try:
            exp_dir.mkdir(parents=True, exist_ok=True)

            config_path = exp_dir / "config.yaml"
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(config_dict, f, default_flow_style=False)

            metrics_path = exp_dir / "metrics.json"
            with open(metrics_path, "w", encoding="utf-8") as f:
                json.dump(metrics_dict, f, indent=2)

            sha256_hash = compute_sha256_dict({"config": config_dict, "metrics": metrics_dict})
            hash_path = exp_dir / "checksum.sha256"
            hash_path.write_text(sha256_hash, encoding="utf-8")

            return sha256_hash
        except Exception as err:
            raise StorageError(f"Failed to save experiment artifact '{experiment_id}': {err}") from err

    def load_artifact(self, experiment_id: str, base_dir: str | Path) -> dict[str, Any]:
        """Load experiment artifact and verify SHA-256 integrity.

        Args:
            experiment_id: Unique experiment identifier.
            base_dir: Base directory path.

        Returns:
            Dictionary containing 'config', 'metrics', and 'sha256' keys.

        Raises:
            StorageError: If artifact files missing or SHA-256 integrity check fails.
        """
        exp_dir = Path(base_dir) / experiment_id
        config_path = exp_dir / "config.yaml"
        metrics_path = exp_dir / "metrics.json"
        hash_path = exp_dir / "checksum.sha256"

        if not (config_path.exists() and metrics_path.exists() and hash_path.exists()):
            raise StorageError(f"Artifact files missing for experiment '{experiment_id}' in {exp_dir}")

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config_dict = yaml.safe_load(f)

            with open(metrics_path, "r", encoding="utf-8") as f:
                metrics_dict = json.load(f)

            stored_hash = hash_path.read_text(encoding="utf-8").strip()
            computed_hash = compute_sha256_dict({"config": config_dict, "metrics": metrics_dict})

            if stored_hash != computed_hash:
                raise StorageError(
                    f"Cryptographic SHA-256 integrity check failed for '{experiment_id}': "
                    f"stored={stored_hash}, computed={computed_hash}",
                    context={"stored_hash": stored_hash, "computed_hash": computed_hash},
                )

            return {
                "config": config_dict,
                "metrics": metrics_dict,
                "sha256": computed_hash,
            }
        except StorageError:
            raise
        except Exception as err:
            raise StorageError(f"Failed to load experiment artifact '{experiment_id}': {err}") from err

    def save_table(self, table: pa.Table, path: str | Path) -> Path:
        """Save PyArrow Table to Parquet file.

        Args:
            table: PyArrow Table object.
            path: Target file path.

        Returns:
            Absolute Path to written file.
        """

        file_path = Path(path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(table, file_path)
            return file_path.resolve()
        except Exception as err:
            raise StorageError(f"Failed to save PyArrow table to {path}: {err}") from err

    def load_table(self, path: str | Path) -> pa.Table:
        """Load PyArrow Table from Parquet file.

        Args:
            path: Source Parquet file path.

        Returns:
            PyArrow Table.
        """
        file_path = Path(path)
        if not file_path.exists():
            raise StorageError(f"Parquet file not found at {file_path}")

        try:
            return pq.read_table(file_path)
        except Exception as err:
            raise StorageError(f"Failed to load PyArrow table from {file_path}: {err}") from err
