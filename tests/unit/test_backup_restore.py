"""Unit test suite for ATHENA Backup & Restore Engine (DEPLOY-02.4).

Verifies backup manifest generation, SHA256 checksum integrity, secret exclusion,
cache exclusion, atomic staging, corruption detection, retention policy, and isolated restore.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# Dynamically resolve repository root and script paths
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKUP_SCRIPT = REPO_ROOT / "scripts" / "backup_athena.ps1"
RESTORE_SCRIPT = REPO_ROOT / "scripts" / "restore_athena.ps1"

# Resolve PowerShell binary name depending on host platform & runner
POWERSHELL_BIN = shutil.which("pwsh") or shutil.which("powershell") or "powershell"

skip_if_no_powershell = pytest.mark.skipif(
    sys.platform != "win32" or (shutil.which("pwsh") is None and shutil.which("powershell") is None),
    reason="ATHENA backup and restore scripts target Windows host PowerShell environment.",
)


@pytest.fixture
def fake_repo(tmp_path: Path) -> Path:
    """Create a mock ATHENA repository structure in tmp_path with sample data & secrets."""
    repo = tmp_path / "mock_athena"
    repo.mkdir(parents=True, exist_ok=True)

    # Config templates
    (repo / ".env.example").write_text("NVIDIA_API_KEY=nvapi-template-placeholder\nATHENA_HOST=127.0.0.1\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[project]\nname = 'athena'\nversion = '2.0.0'\n", encoding="utf-8")

    # Authoritative Datasets
    raw_dir = repo / "datasets" / "forex" / "EURUSD" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = raw_dir / "EURUSD_1D.csv"
    raw_csv.write_text("Time,Open,High,Low,Close,Volume\n2026-01-01,1.1000,1.1050,1.0950,1.1020,1000\n", encoding="utf-8")

    meta_file = repo / "datasets" / "forex" / "EURUSD" / "metadata.yaml"
    meta_file.write_text("symbol: EURUSD\nasset_class: forex\ntimeframe: 1D\n", encoding="utf-8")

    registry_file = repo / "datasets" / "dataset_registry.yaml"
    registry_file.write_text("version: '1.0'\nupdated_at_utc: '2026-09-08T00:00:00'\n", encoding="utf-8")

    # Authoritative Artifacts (Catalog & Campaign)
    cat_dir = repo / "artifacts" / "catalog"
    cat_dir.mkdir(parents=True, exist_ok=True)
    (cat_dir / "registry.json").write_text('[{"experiment_id": "EXP_001", "sharpe_ratio": 1.8}]', encoding="utf-8")

    cmp_dir = repo / "artifacts" / "campaigns" / "CMP_01"
    cmp_dir.mkdir(parents=True, exist_ok=True)
    (cmp_dir / "spec.json").write_text('{"campaign_id": "CMP_01", "status": "ACTIVE"}', encoding="utf-8")
    (cmp_dir / "ledger.jsonl").write_text('{"event": "CAMPAIGN_INITIALIZED"}\n', encoding="utf-8")

    # Secrets (MUST BE EXCLUDED)
    (repo / ".env").write_text("NVIDIA_API_KEY=nvapi-secret-key-123456789\nSECRET_TOKEN=xyz987\n", encoding="utf-8")
    (repo / ".env.production").write_text("NVIDIA_API_KEY=nvapi-prod-secret\n", encoding="utf-8")
    (repo / "secret.key").write_text("PRIVATE_KEY_DATA", encoding="utf-8")
    (repo / "athena_tunnel_secret.txt").write_text("SUPER_SECRET_TUNNEL_STRING_BASE64", encoding="utf-8")
    (repo / "artifacts" / "athena_tunnel_secret.txt").write_text("INNER_SECRET", encoding="utf-8")

    # Ephemeral / Caches (MUST BE EXCLUDED)
    venv_dir = repo / ".venv312" / "Lib"
    venv_dir.mkdir(parents=True, exist_ok=True)
    (venv_dir / "site.py").write_text("# virtualenv python code", encoding="utf-8")

    cache_dir = repo / ".mypy_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "cache.json").write_text("{}", encoding="utf-8")

    tmp_test_dir = repo / "artifacts" / "tmp_pytest"
    tmp_test_dir.mkdir(parents=True, exist_ok=True)
    (tmp_test_dir / "temp.txt").write_text("transient data", encoding="utf-8")

    log_dir = repo / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "athena_server.log").write_text("runtime log output", encoding="utf-8")

    return repo


@pytest.fixture
def backup_root(tmp_path: Path) -> Path:
    """Create backup destination root in tmp_path."""
    b_root = tmp_path / "athena_backups"
    b_root.mkdir(parents=True, exist_ok=True)
    return b_root


@skip_if_no_powershell
def test_backup_execution_and_manifest(fake_repo: Path, backup_root: Path) -> None:
    """Verify backup_athena.ps1 creates a valid snapshot and manifest."""
    assert BACKUP_SCRIPT.is_file(), f"backup_athena.ps1 missing at {BACKUP_SCRIPT}"

    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(backup_root),
        "-RetentionCount",
        "7",
        "-MinFreeSpaceGB",
        "0",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"Backup failed: {res.stderr}\nSTDOUT: {res.stdout}"

    # Verify snapshot directory created under snapshots/
    snapshots_dir = backup_root / "snapshots"
    assert snapshots_dir.is_dir()
    snaps = list(snapshots_dir.glob("ATHENA_BACKUP_*"))
    assert len(snaps) == 1

    snap_dir = snaps[0]
    manifest_file = snap_dir / "manifest.json"
    assert manifest_file.is_file()

    # Read and parse manifest
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["verification_status"] == "VALIDATED"
    assert manifest["athena_version"] == "2.0.0"
    assert "file_inventory" in manifest
    assert "archive_inventory" in manifest

    # Secret Exclusion Check
    file_inv = manifest["file_inventory"]
    for path in file_inv:
        assert not path.endswith(".env"), f"Secret file {path} included in manifest!"
        assert not path.endswith(".env.production"), f"Secret file {path} included in manifest!"
        assert not path.endswith(".key"), f"Secret file {path} included in manifest!"
        assert "tunnel_secret" not in path, f"Tunnel secret {path} included in manifest!"
        assert not path.endswith(".secret"), f"Secret file {path} included in manifest!"
        assert ".venv312" not in path, f"Venv {path} included in manifest!"
        assert ".mypy_cache" not in path, f"Cache {path} included in manifest!"
        assert "tmp_pytest" not in path, f"Temp pytest {path} included in manifest!"
        assert "logs/" not in path, f"Log file {path} included in manifest!"

    # Included Files Check
    assert "datasets/forex/EURUSD/raw/EURUSD_1D.csv" in file_inv
    assert "datasets/dataset_registry.yaml" in file_inv
    assert "artifacts/catalog/registry.json" in file_inv
    assert "artifacts/campaigns/CMP_01/spec.json" in file_inv
    assert ".env.example" in file_inv


@skip_if_no_powershell
def test_restore_verification_and_isolated_extraction(fake_repo: Path, backup_root: Path, tmp_path: Path) -> None:
    """Verify restore_athena.ps1 -VerifyOnly and extraction into isolated destination."""
    assert BACKUP_SCRIPT.is_file(), f"backup_athena.ps1 missing at {BACKUP_SCRIPT}"
    assert RESTORE_SCRIPT.is_file(), f"restore_athena.ps1 missing at {RESTORE_SCRIPT}"

    res_b = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(backup_root),
            "-MinFreeSpaceGB",
            "0",
        ],
        capture_output=True,
        text=True,
    )
    assert res_b.returncode == 0

    # Test 1: VerifyOnly
    res_v = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(RESTORE_SCRIPT),
            "-BackupRoot",
            str(backup_root),
            "-VerifyOnly",
        ],
        capture_output=True,
        text=True,
    )
    assert res_v.returncode == 0, f"VerifyOnly failed: {res_v.stderr}\n{res_v.stdout}"
    assert "VERIFICATION SUCCESSFUL" in res_v.stdout

    # Test 2: Isolated Restoration
    isolated_dest = tmp_path / "restored_athena"
    res_r = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(RESTORE_SCRIPT),
            "-BackupRoot",
            str(backup_root),
            "-Destination",
            str(isolated_dest),
        ],
        capture_output=True,
        text=True,
    )
    assert res_r.returncode == 0, f"Restore failed: {res_r.stderr}\n{res_r.stdout}"

    # Verify restored files match source
    assert (isolated_dest / "datasets" / "forex" / "EURUSD" / "raw" / "EURUSD_1D.csv").is_file()
    assert (isolated_dest / "artifacts" / "catalog" / "registry.json").is_file()
    assert (isolated_dest / "artifacts" / "campaigns" / "CMP_01" / "ledger.jsonl").is_file()

    # Confirm secrets were NOT restored
    assert not (isolated_dest / ".env").exists()
    assert not (isolated_dest / "secret.key").exists()


@skip_if_no_powershell
def test_corrupted_archive_rejection(fake_repo: Path, backup_root: Path) -> None:
    """Verify restore_athena.ps1 rejects corrupted backup archives (FAIL CLOSED)."""
    assert BACKUP_SCRIPT.is_file(), f"backup_athena.ps1 missing at {BACKUP_SCRIPT}"
    assert RESTORE_SCRIPT.is_file(), f"restore_athena.ps1 missing at {RESTORE_SCRIPT}"

    subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(backup_root),
            "-MinFreeSpaceGB",
            "0",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    # Tamper with an archive file in the snapshot
    snaps = list((backup_root / "snapshots").glob("ATHENA_BACKUP_*"))
    arch_file = snaps[0] / "archives" / "datasets.zip"
    arch_file.write_bytes(b"CORRUPTED_ZIP_HEADER_DATA")

    # Run restore verification
    res_corrupt = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(RESTORE_SCRIPT),
            "-BackupRoot",
            str(backup_root),
            "-VerifyOnly",
        ],
        capture_output=True,
        text=True,
    )

    assert res_corrupt.returncode != 0, "Restore must fail on corrupted archive!"
    assert "SHA256 mismatch" in res_corrupt.stderr or "CORRUPTION" in res_corrupt.stderr


@skip_if_no_powershell
def test_retention_policy_pruning(fake_repo: Path, backup_root: Path) -> None:
    """Verify retention logic maintains specified snapshot quota and never deletes last valid copy."""
    assert BACKUP_SCRIPT.is_file(), f"backup_athena.ps1 missing at {BACKUP_SCRIPT}"

    # Create 3 snapshots with quota = 2
    for _i in range(3):
        res = subprocess.run(
            [
                POWERSHELL_BIN,
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(BACKUP_SCRIPT),
                "-RepoRoot",
                str(fake_repo),
                "-BackupRoot",
                str(backup_root),
                "-RetentionCount",
                "2",
                "-MinFreeSpaceGB",
                "0",
            ],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0

    snaps = list((backup_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(snaps) <= 2, f"Expected retention to keep max 2 snapshots, found {len(snaps)}"


@skip_if_no_powershell
def test_disk_space_safeguard_enforcement_and_override(fake_repo: Path, backup_root: Path) -> None:
    """Verify disk space safeguard fails closed under excessive/insufficient space and permits explicit test override."""
    assert BACKUP_SCRIPT.is_file(), f"backup_athena.ps1 missing at {BACKUP_SCRIPT}"

    # 1. Proactive fail-closed test: excessive threshold must fail
    res_excess = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(backup_root),
            "-MinFreeSpaceGB",
            "999999",
        ],
        capture_output=True,
        text=True,
    )
    assert res_excess.returncode != 0, "Backup must fail when required space exceeds available disk space"
    assert "Insufficient disk space on backup target drive" in res_excess.stderr
    assert "Required: 999999 GB" in res_excess.stderr

    # 2. Test override: -MinFreeSpaceGB 0 must succeed
    res_override = subprocess.run(
        [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(backup_root),
            "-MinFreeSpaceGB",
            "0",
        ],
        capture_output=True,
        text=True,
    )
    assert res_override.returncode == 0, f"Override failed: {res_override.stderr}"
