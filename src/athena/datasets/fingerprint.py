"""Fingerprint Engine for ATHENA v3 Dataset Management Platform.

Computes SHA-256 cryptographic hashes of market files and generates sequential dataset IDs (DS_000001, DS_000002).
"""

import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow as pa


class FingerprintEngine:
    """Computes SHA-256 file digests and manages sequential dataset ID allocation."""

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        """Compute SHA-256 hex digest of file in 64KB chunks."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def compute_file_metadata(file_path: Path, table: pa.Table) -> dict[str, Any]:
        """Extract file size, row count, and column metadata."""
        size_bytes = file_path.stat().st_size if file_path.is_file() else 0
        return {
            "size_bytes": size_bytes,
            "rows": table.num_rows,
            "columns": list(table.column_names),
        }

    @staticmethod
    def generate_dataset_id(counter_file: Path) -> str:
        """Generate and persist next sequential Dataset ID (e.g. DS_000001, DS_000002)."""
        counter_file.parent.mkdir(parents=True, exist_ok=True)
        current_counter = 0

        if counter_file.is_file():
            try:
                with open(counter_file, encoding="utf-8") as f:
                    data = json.load(f)
                    current_counter = int(data.get("counter", 0))
            except Exception:
                current_counter = 0

        next_counter = current_counter + 1
        with open(counter_file, "w", encoding="utf-8") as f:
            json.dump({"counter": next_counter}, f, indent=2)

        return f"DS_{next_counter:06d}"
