"""Fail-Closed Empirical Provenance Verification Engine for ATHENA R001.

Enforces strict reproducible research governance by verifying:
1. Clean Git repository state and dynamically querying HEAD revision hash.
2. Cryptographic SHA-256 integrity of raw/processed Parquet market data files against registered specifications.
3. System, dependency, specification, and execution environment logging.
"""

import hashlib
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from athena.research.r001.models import (
    ProvenanceMetadata,
    R001DataValidationError,
    R001Error,
)


class R001ProvenanceVerifier:
    """Fail-closed provenance verification engine."""

    @staticmethod
    def get_git_revision() -> str:
        """Return full 40-character SHA-1 hash of current HEAD git commit."""
        try:
            cmd = ["git", "rev-parse", "HEAD"]
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
            return out.decode("ascii").strip()
        except Exception as err:
            raise R001Error(f"Failed to query git HEAD revision hash: {err}") from err

    @staticmethod
    def verify_git_clean(allow_dirty: bool = False) -> str:
        """Verify git working tree has no uncommitted or untracked changes.

        Returns HEAD commit hash if clean.
        Raises R001Error if working tree is dirty and allow_dirty is False.
        """
        git_hash = R001ProvenanceVerifier.get_git_revision()
        if allow_dirty:
            return git_hash

        try:
            status_cmd = ["git", "status", "--porcelain"]
            status_out = subprocess.check_output(status_cmd, stderr=subprocess.DEVNULL).decode("utf-8").strip()
            if status_out:
                raise R001Error(
                    "Empirical provenance failure: Git working tree contains uncommitted or untracked changes.",
                    context={"git_status": status_out, "git_revision": git_hash},
                )
            return git_hash
        except subprocess.CalledProcessError as err:
            raise R001Error(f"Failed to check git working tree status: {err}") from err

    @staticmethod
    def compute_sha256(filepath: str | Path) -> str:
        """Calculate SHA-256 hash of a file on disk."""
        path = Path(filepath)
        if not path.is_file():
            raise R001DataValidationError(f"File not found for SHA-256 calculation: {path}")

        sha = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                sha.update(chunk)
        return sha.hexdigest()

    @staticmethod
    def verify_dataset_file(filepath: str | Path, expected_sha256: str) -> bool:
        """Verify file existence and SHA-256 checksum against expected hash.

        Raises R001DataValidationError on mismatch or missing file.
        """
        path = Path(filepath)
        if not path.is_file():
            raise R001DataValidationError(f"Dataset file missing at path: {path}")

        actual_sha = R001ProvenanceVerifier.compute_sha256(path)
        if actual_sha.lower() != expected_sha256.lower():
            raise R001DataValidationError(
                f"Dataset integrity mismatch for {path.name}: expected {expected_sha256}, got {actual_sha}",
                context={"filepath": str(path), "expected": expected_sha256, "actual": actual_sha},
            )
        return True

    @staticmethod
    def verify_spec_file(spec_path: str | Path = "docs/research/R001_MARKET_SESSION_STRUCTURE.md") -> str:
        """Verify frozen specification file exists on disk and compute its SHA-256 content hash."""
        path = Path(spec_path)
        if not path.is_file():
            raise R001Error(f"Frozen R001 specification file missing at path: {path}")
        return R001ProvenanceVerifier.compute_sha256(path)

    @staticmethod
    def verify_registry_file(registry_path: str | Path = "datasets/dataset_registry.yaml") -> str:
        """Verify dataset registry file exists on disk and compute its SHA-256 content hash."""
        path = Path(registry_path)
        if not path.is_file():
            raise R001Error(f"Dataset registry file missing at path: {path}")
        return R001ProvenanceVerifier.compute_sha256(path)

    @staticmethod
    def capture_dependencies() -> dict[str, str]:
        """Capture runtime versions of core scientific libraries."""
        deps: dict[str, str] = {}
        for pkg in ("numpy", "scipy", "pyarrow", "pydantic"):
            try:
                mod = __import__(pkg)
                deps[pkg] = str(getattr(mod, "__version__", "unknown"))
            except Exception:
                deps[pkg] = "not-installed"
        return deps

    @staticmethod
    def capture_environment(
        execution_mode: str = "MODE_A",
        dataset_ids: list[str] | None = None,
        dataset_hashes: dict[str, str] | None = None,
        dataset_paths: dict[str, str] | None = None,
        symbols: list[str] | None = None,
        timeframes: list[str] | None = None,
        registry_path: str | Path | None = "datasets/dataset_registry.yaml",
        spec_path: str | Path | None = "docs/research/R001_MARKET_SESSION_STRUCTURE.md",
        allow_dirty_git: bool = False,
    ) -> ProvenanceMetadata:
        """Capture complete system, git, dataset, and specification provenance metadata."""
        if execution_mode == "MODE_B" and allow_dirty_git:
            raise R001Error("Dirty git working tree is strictly prohibited for empirical Mode B execution.")

        git_hash = R001ProvenanceVerifier.get_git_revision()
        is_clean = True
        try:
            status_out = subprocess.check_output(["git", "status", "--porcelain"], stderr=subprocess.DEVNULL).decode("utf-8").strip()
            if status_out:
                is_clean = False
        except Exception:
            is_clean = False

        if not is_clean and not allow_dirty_git:
            raise R001Error("Cannot capture clean provenance metadata: Git working tree is dirty.")

        reg_hash: str | None = None
        if registry_path and Path(registry_path).is_file():
            reg_hash = R001ProvenanceVerifier.compute_sha256(registry_path)

        spec_hash = ""
        if spec_path and Path(spec_path).is_file():
            spec_hash = R001ProvenanceVerifier.compute_sha256(spec_path)

        ds_ids = list(dataset_ids or [])
        ds_hashes = dict(dataset_hashes or {})
        ds_paths = dict(dataset_paths or {})
        sym_list = list(symbols or [])
        tf_list = list(timeframes or [])

        return ProvenanceMetadata(
            git_revision=git_hash,
            is_git_clean=is_clean,
            registry_hash=reg_hash,
            dataset_ids=ds_ids,
            dataset_hashes=ds_hashes,
            dataset_paths=ds_paths,
            symbols=sym_list,
            timeframes=tf_list,
            python_version=sys.version.split()[0],
            platform_info=f"{platform.system()} {platform.release()} ({platform.machine()})",
            cpu_count=os.cpu_count() or 1,
            dependencies=R001ProvenanceVerifier.capture_dependencies(),
            r001_spec_version="3.1.0",
            r001_spec_hash=spec_hash,
            research_revision="R001",
            execution_mode=execution_mode,
            timestamp_utc=datetime.now(UTC).isoformat(),
            verified_datasets_count=len(ds_ids),
        )
