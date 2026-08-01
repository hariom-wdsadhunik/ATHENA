"""Metadata, lineage, and cryptographic hash verification primitives.

Provides lineage tagging, SHA-256 artifact hash computation, and environment context tags.
"""

import hashlib
import json
import platform
import sys
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExecutionMetadata:
    """Immutable execution context and environment metadata tag."""

    run_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    python_version: str = field(default_factory=lambda: sys.version.split()[0])
    platform_system: str = field(default_factory=platform.system)
    platform_machine: str = field(default_factory=platform.machine)
    random_seed: int = 42

    def to_dict(self) -> dict[str, Any]:
        """Convert metadata to dictionary with ISO-8601 timestamps."""
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        return data


def compute_sha256_bytes(content: bytes) -> str:
    """Compute hex-encoded SHA-256 cryptographic digest of raw bytes content.

    Args:
        content: Raw bytes.

    Returns:
        64-character hex string SHA-256 digest.
    """
    return hashlib.sha256(content).hexdigest()


def compute_sha256_dict(data: dict[str, Any]) -> str:
    """Compute hex-encoded SHA-256 cryptographic digest of a dictionary payload.

    Args:
        data: Dictionary payload.

    Returns:
        64-character hex string SHA-256 digest of canonical JSON.
    """

    canonical_json = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
    return compute_sha256_bytes(canonical_json)


def compute_sha256_file(file_path: str | Path) -> str:
    """Compute hex-encoded SHA-256 cryptographic digest of a file on disk.

    Args:
        file_path: Path to target file.

    Returns:
        64-character hex string SHA-256 digest.
    """
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

