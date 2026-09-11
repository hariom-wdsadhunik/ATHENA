"""Unit and Integration Tests for R001 Provenance Verifier Module."""

import tempfile
from pathlib import Path

import pytest

from athena.research.r001.models import R001DataValidationError, R001Error
from athena.research.r001.provenance import R001ProvenanceVerifier


def test_get_git_revision() -> None:
    """Verify get_git_revision returns a valid 40-character SHA hash."""
    rev = R001ProvenanceVerifier.get_git_revision()
    assert isinstance(rev, str)
    assert len(rev) == 40


def test_verify_git_clean_or_allow_dirty() -> None:
    """Verify git clean check or allow_dirty behavior."""
    rev = R001ProvenanceVerifier.verify_git_clean(allow_dirty=True)
    assert len(rev) == 40


def test_sha256_computation_and_verification() -> None:
    """Verify SHA-256 calculation and file validation."""
    with tempfile.NamedTemporaryFile(mode="wb", delete=False) as tmp:
        tmp.write(b"ATHENA R001 PROVENANCE TEST DATA")
        tmp_path = Path(tmp.name)

    try:
        expected_sha = R001ProvenanceVerifier.compute_sha256(tmp_path)
        assert len(expected_sha) == 64

        # Verification success
        assert R001ProvenanceVerifier.verify_dataset_file(tmp_path, expected_sha) is True

        # Verification failure on invalid hash
        wrong_sha = "0" * 64
        with pytest.raises(R001DataValidationError) as exc:
            R001ProvenanceVerifier.verify_dataset_file(tmp_path, wrong_sha)
        assert "Dataset integrity mismatch" in str(exc.value)

    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_verify_missing_file_raises_error() -> None:
    """Verify error raised when verifying non-existent file."""
    fake_path = Path("non_existent_file_12345.parquet")
    with pytest.raises(R001DataValidationError) as exc:
        R001ProvenanceVerifier.verify_dataset_file(fake_path, "0" * 64)
    assert "Dataset file missing" in str(exc.value)


def test_capture_environment_metadata() -> None:
    """Verify capture_environment metadata structure."""
    meta = R001ProvenanceVerifier.capture_environment(
        execution_mode="MODE_A",
        dataset_ids=["DS_TEST_1", "DS_TEST_2"],
        dataset_hashes={"DS_TEST_1": "a" * 64, "DS_TEST_2": "b" * 64},
        dataset_paths={"DS_TEST_1": "p1.parquet", "DS_TEST_2": "p2.parquet"},
        symbols=["EURUSD", "GBPUSD"],
        timeframes=["5m", "15m"],
        allow_dirty_git=True,
    )
    assert len(meta.git_revision) == 40
    assert meta.verified_datasets_count == 2
    assert len(meta.python_version) > 0
    assert len(meta.platform_info) > 0
    assert "numpy" in meta.dependencies
    assert "scipy" in meta.dependencies
    assert "pyarrow" in meta.dependencies


def test_verify_spec_file_and_missing_spec() -> None:
    """Verify specification file validation and missing spec fail-closed."""
    spec_sha = R001ProvenanceVerifier.verify_spec_file()
    assert len(spec_sha) == 64

    with pytest.raises(R001Error) as exc:
        R001ProvenanceVerifier.verify_spec_file("non_existent_spec_path.md")
    assert "Frozen R001 specification file missing" in str(exc.value)


def test_verify_registry_file_and_missing_registry() -> None:
    """Verify registry file validation and missing registry fail-closed."""
    reg_sha = R001ProvenanceVerifier.verify_registry_file()
    assert len(reg_sha) == 64

    with pytest.raises(R001Error) as exc:
        R001ProvenanceVerifier.verify_registry_file("non_existent_registry.yaml")
    assert "Dataset registry file missing" in str(exc.value)


def test_mode_b_dirty_git_strictly_prohibited() -> None:
    """Verify Mode B explicitly prohibits allow_dirty_git."""
    with pytest.raises(R001Error) as exc:
        R001ProvenanceVerifier.capture_environment(execution_mode="MODE_B", allow_dirty_git=True)
    assert "Dirty git working tree is strictly prohibited for empirical Mode B execution" in str(exc.value)

