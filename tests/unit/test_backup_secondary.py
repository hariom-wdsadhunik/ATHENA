"""Unit test suite for ATHENA Secondary Backup Replication Engine (ENG-31).

Verifies two-phase staging, publication invariant, full direct SHA-256 verification,
completion marker generation, bounded retention, concurrency mutex locking, path safety,
stale snapshot detection, idempotency, and full disaster recovery restore.
"""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKUP_SCRIPT = REPO_ROOT / "scripts" / "backup_athena.ps1"
REPLICATE_SCRIPT = REPO_ROOT / "scripts" / "replicate_athena_backup.ps1"
RESTORE_SCRIPT = REPO_ROOT / "scripts" / "restore_athena.ps1"

POWERSHELL_BIN = shutil.which("pwsh") or shutil.which("powershell") or "powershell"

skip_if_no_powershell = pytest.mark.skipif(
    sys.platform != "win32" or (shutil.which("pwsh") is None and shutil.which("powershell") is None),
    reason="ATHENA backup and replication scripts target Windows host PowerShell environment.",
)


@pytest.fixture
def fake_repo(tmp_path: Path) -> Path:
    """Create a mock ATHENA repository structure in tmp_path with sample data & secrets."""
    repo = tmp_path / "mock_athena"
    repo.mkdir(parents=True, exist_ok=True)

    # Config templates
    (repo / ".env.example").write_text(
        "NVIDIA_API_KEY=nvapi-template-placeholder\nATHENA_HOST=127.0.0.1\n", encoding="utf-8"
    )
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

    # Authoritative Artifacts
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

    # Ephemeral / Caches (MUST BE EXCLUDED)
    venv_dir = repo / ".venv312" / "Lib"
    venv_dir.mkdir(parents=True, exist_ok=True)
    (venv_dir / "site.py").write_text("# virtualenv python code", encoding="utf-8")

    cache_dir = repo / ".mypy_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "cache.json").write_text("{}", encoding="utf-8")

    return repo


@pytest.fixture
def primary_root(tmp_path: Path) -> Path:
    """Create isolated primary backup destination root."""
    b_root = tmp_path / "primary_backups"
    b_root.mkdir(parents=True, exist_ok=True)
    return b_root


@pytest.fixture
def secondary_root(tmp_path: Path) -> Path:
    """Create isolated secondary backup destination root."""
    s_root = tmp_path / "secondary_backups"
    s_root.mkdir(parents=True, exist_ok=True)
    return s_root


def _run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Helper to run a process and capture output."""
    return subprocess.run(cmd, capture_output=True, text=True)


@skip_if_no_powershell
def test_01_successful_primary_backup_replicates_to_secondary(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-01: Successful primary backup replicates atomically to secondary storage."""
    assert BACKUP_SCRIPT.is_file()
    assert REPLICATE_SCRIPT.is_file()

    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryRetentionCount",
        "3",
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    res = _run_cmd(cmd)
    assert res.returncode == 0, f"Backup failed: {res.stderr}\nSTDOUT: {res.stdout}"

    # Verify primary snapshot exists
    p_snaps = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(p_snaps) == 1
    p_snap = p_snaps[0]

    # Verify secondary snapshot exists
    s_snaps = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps) == 1
    s_snap = s_snaps[0]
    assert s_snap.name == p_snap.name

    # Check publication invariant files
    manifest_path = s_snap / "manifest.json"
    marker_path = s_snap / ".replication_complete"
    assert manifest_path.is_file()
    assert marker_path.is_file()

    # Verify marker schema & content
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    assert marker["status"] == "VALIDATED"
    assert marker["integrity_mode"] == "FULL_SHA256"
    assert marker["backup_id"] == p_snap.name
    assert "manifest_sha256" in marker
    assert "replication_timestamp_utc" in marker

    # Verify all archives present on secondary
    arch_dir = s_snap / "archives"
    assert (arch_dir / "datasets.zip").is_file()
    assert (arch_dir / "artifacts.zip").is_file()
    assert (arch_dir / "config.zip").is_file()


@skip_if_no_powershell
def test_02_primary_failure_prevents_secondary_replication(
    tmp_path: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-02: Primary backup failure immediately halts execution; secondary remains uncreated."""
    nonexistent_repo = tmp_path / "nonexistent_repo"

    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(nonexistent_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    res = _run_cmd(cmd)
    assert res.returncode != 0
    assert "PRIMARY_BACKUP_FAILED" in res.stdout or "does not exist" in res.stderr

    # Secondary should have no snapshots directory or empty
    sec_snaps = secondary_root / "snapshots"
    if sec_snaps.exists():
        assert len(list(sec_snaps.glob("ATHENA_BACKUP_*"))) == 0


@skip_if_no_powershell
def test_03_secondary_unavailable_preserves_successful_primary(
    fake_repo: Path, primary_root: Path, tmp_path: Path
) -> None:
    """TEST-03: Secondary target unavailability preserves valid primary backup without rollback."""
    # Create a regular file where the secondary directory should be to force creation/access failure
    blocked_target = tmp_path / "blocked_secondary_file"
    blocked_target.write_text("blocking file", encoding="utf-8")

    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(blocked_target),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    res = _run_cmd(cmd)
    # Must fail because secondary was requested and failed
    assert res.returncode != 0

    # CRITICAL INVARIANT: Primary snapshot must still exist and be VALIDATED!
    p_snaps = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(p_snaps) == 1, "Primary backup was unexpectedly rolled back or deleted!"
    manifest = json.loads((p_snaps[0] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["verification_status"] == "VALIDATED"


@skip_if_no_powershell
def test_04_secondary_write_failure_preserves_last_known_good(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-04: Failed secondary transfer preserves existing last-known-good snapshot."""
    # 1. Create first successful snapshot on primary and secondary
    cmd1 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    res1 = _run_cmd(cmd1)
    assert res1.returncode == 0

    s_snaps_initial = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps_initial) == 1
    first_snap_id = s_snaps_initial[0].name

    # 2. Replicate a dummy non-existent primary snapshot to test secondary failure handling
    cmd2 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(primary_root / "snapshots" / "NONEXISTENT_DIR"),
        "-SecondaryTarget",
        str(secondary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    res2 = _run_cmd(cmd2)
    assert res2.returncode != 0

    # 3. Verify original secondary snapshot is still intact and validated
    s_snaps_after = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps_after) == 1
    assert s_snaps_after[0].name == first_snap_id
    assert (s_snaps_after[0] / ".replication_complete").is_file()


@skip_if_no_powershell
def test_05_secondary_checksum_mismatch_fails_closed(
    fake_repo: Path, primary_root: Path, secondary_root: Path, tmp_path: Path
) -> None:
    """TEST-05: Direct SHA-256 verification fails closed on archive hash mismatch."""
    # Create valid primary snapshot
    cmd1 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    res1 = _run_cmd(cmd1)
    assert res1.returncode == 0

    p_snap = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]

    # Create a copy of primary snapshot with a tampered archive
    tampered_snap = tmp_path / "tampered_primary" / p_snap.name
    shutil.copytree(p_snap, tampered_snap)
    (tampered_snap / "archives" / "datasets.zip").write_bytes(b"TAMPERED_CONTENT_HASH_MISMATCH")

    cmd_rep = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(tampered_snap),
        "-SecondaryTarget",
        str(secondary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    res_rep = _run_cmd(cmd_rep)
    assert res_rep.returncode == 1
    assert "CRITICAL CORRUPTION" in res_rep.stderr or "mismatch" in res_rep.stderr.lower()

    # Must NOT publish to snapshots
    s_snaps = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps) == 0

    # Staging must be cleaned up
    assert not (secondary_root / ".staging" / p_snap.name).exists()


@skip_if_no_powershell
def test_06_interrupted_replication_never_publishes_partial_snapshot(
    secondary_root: Path,
) -> None:
    """TEST-06: Partial or interrupted snapshot missing completion marker is rejected."""
    incomplete_snap = secondary_root / "snapshots" / "ATHENA_BACKUP_PARTIAL"
    incomplete_snap.mkdir(parents=True, exist_ok=True)
    (incomplete_snap / "manifest.json").write_text('{"verification_status": "VALIDATED"}', encoding="utf-8")
    # Notice: .replication_complete is omitted!

    # 1. Attempt to restore from secondary without specifying ID: resolves no valid snapshots
    cmd_rest1 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(RESTORE_SCRIPT),
        "-BackupRoot",
        str(secondary_root),
        "-FromSecondary",
        "-VerifyOnly",
    ]
    res_rest1 = _run_cmd(cmd_rest1)
    assert res_rest1.returncode != 0
    assert "no valid backup snapshots found" in res_rest1.stderr.lower()

    # 2. Attempt to restore specifying the partial snapshot directly: fails on missing marker
    cmd_rest2 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(RESTORE_SCRIPT),
        "-BackupRoot",
        str(secondary_root),
        "-SnapshotId",
        "ATHENA_BACKUP_PARTIAL",
        "-FromSecondary",
        "-VerifyOnly",
    ]
    res_rest2 = _run_cmd(cmd_rest2)
    assert res_rest2.returncode != 0
    assert "replication completion marker" in res_rest2.stderr or "missing" in res_rest2.stderr.lower()


@skip_if_no_powershell
def test_07_stale_secondary_detection(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-07: Stale secondary detection triggers warning when latest snapshot exceeds threshold."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd).returncode == 0

    # Age the secondary snapshot to 72 hours ago
    s_snap = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]
    past_time = time.time() - (72 * 3600)
    os.utime(s_snap, (past_time, past_time))

    # Run status check with 48h stale threshold
    cmd_status = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-SecondaryTarget",
        str(secondary_root),
        "-CheckStatusOnly",
        "-StaleThresholdHours",
        "48",
        "-MinFreeSpaceGB",
        "0",
    ]
    res_status = _run_cmd(cmd_status)
    assert res_status.returncode == 0
    assert "SECONDARY_STALE" in res_status.stdout


@skip_if_no_powershell
def test_08_retry_after_secondary_failure(
    fake_repo: Path, primary_root: Path, secondary_root: Path, tmp_path: Path
) -> None:
    """TEST-08: Replication retry succeeds after resolving temporary failure condition."""
    # 1. Create valid primary backup
    cmd1 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd1).returncode == 0
    p_snap = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]

    # 2. Attempt replication to an unwritable location -> fails
    blocked = tmp_path / "blocked_file"
    blocked.write_text("blocked", encoding="utf-8")
    cmd_fail = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(p_snap),
        "-SecondaryTarget",
        str(blocked),
        "-MinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd_fail).returncode == 1

    # 3. Retry replication to valid secondary root -> succeeds
    cmd_retry = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(p_snap),
        "-SecondaryTarget",
        str(secondary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    res_retry = _run_cmd(cmd_retry)
    assert res_retry.returncode == 0
    assert "SECONDARY_CURRENT" in res_retry.stdout

    # Snapshot is published
    s_snap = secondary_root / "snapshots" / p_snap.name
    assert (s_snap / ".replication_complete").is_file()


@skip_if_no_powershell
def test_09_duplicate_replication_is_idempotent(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-09: Duplicate replication of an already verified snapshot is idempotent and skipped."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd).returncode == 0
    p_snap = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]

    # Replicate second time
    cmd_rep2 = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(p_snap),
        "-SecondaryTarget",
        str(secondary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    res2 = _run_cmd(cmd_rep2)
    assert res2.returncode == 0
    assert "Skipping transfer" in res2.stdout or "already exists" in res2.stdout


@skip_if_no_powershell
def test_10_retention_keeps_3_newest_valid_snapshots(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-10: Secondary retention maintains quota of 3 newest valid snapshots and prunes oldest."""
    for i in range(4):
        # Update a file slightly to ensure unique timestamps/content
        (fake_repo / "datasets" / "dataset_registry.yaml").write_text(
            f"version: '1.{i}'\nupdated_at_utc: '2026-09-08T00:00:0{i}'\n", encoding="utf-8"
        )
        cmd = [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(primary_root),
            "-MinFreeSpaceGB",
            "0",
            "-EnableSecondaryReplication",
            "-SecondaryTarget",
            str(secondary_root),
            "-SecondaryRetentionCount",
            "3",
            "-SecondaryMinFreeSpaceGB",
            "0",
        ]
        assert _run_cmd(cmd).returncode == 0
        time.sleep(1)

    s_snaps = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps) == 3, f"Expected exactly 3 snapshots on secondary, found {len(s_snaps)}"


@skip_if_no_powershell
def test_11_retention_never_deletes_final_valid_snapshot(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-11: Retention guard never deletes the last remaining valid secondary snapshot."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryRetentionCount",
        "1",
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd).returncode == 0

    s_snaps = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps) == 1

    # Call replication with retention quota = 1 on the single snapshot
    p_snap = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]
    cmd_rep = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-PrimarySnapshotDir",
        str(p_snap),
        "-SecondaryTarget",
        str(secondary_root),
        "-RetentionCount",
        "1",
        "-MinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd_rep).returncode == 0

    s_snaps_after = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(s_snaps_after) == 1, "Last remaining valid snapshot was deleted!"


@skip_if_no_powershell
def test_12_concurrent_execution_mutex_protection(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-12: Concurrency lock (Global\\ATHENA_BACKUP_ENGINE_MUTEX) prevents overlap with exit code 2."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_mutex_w = kernel32.CreateMutexW
    create_mutex_w.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    create_mutex_w.restype = wintypes.HANDLE

    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    # Acquire global mutex in current process
    mutex_handle = create_mutex_w(None, True, "Global\\ATHENA_BACKUP_ENGINE_MUTEX")
    assert mutex_handle != 0, f"Failed to create test mutex: {ctypes.get_last_error()}"

    try:
        cmd = [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKUP_SCRIPT),
            "-RepoRoot",
            str(fake_repo),
            "-BackupRoot",
            str(primary_root),
            "-MinFreeSpaceGB",
            "0",
        ]
        res = _run_cmd(cmd)
        assert res.returncode == 2, f"Expected returncode 2 on mutex lock contention, got {res.returncode}"
        assert "CONCURRENCY_LOCK_FAILED" in res.stdout or "active" in res.stderr
    finally:
        close_handle(mutex_handle)


@skip_if_no_powershell
def test_13_credential_leakage_scan(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-13: Comprehensive credential scan across stdout, stderr, manifests, and markers."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    res = _run_cmd(cmd)
    assert res.returncode == 0

    prohibited = [
        "nvapi-secret-key-123456789",
        "SECRET_TOKEN",
        "xyz987",
        "PRIVATE_KEY_DATA",
        "nvapi-prod-secret",
    ]

    # Scan stdout & stderr
    for secret in prohibited:
        assert secret not in res.stdout, f"Secret leaked in stdout: {secret}"
        assert secret not in res.stderr, f"Secret leaked in stderr: {secret}"

    # Scan secondary manifest & completion marker
    s_snap = list((secondary_root / "snapshots").glob("ATHENA_BACKUP_*"))[0]
    manifest_text = (s_snap / "manifest.json").read_text(encoding="utf-8")
    marker_text = (s_snap / ".replication_complete").read_text(encoding="utf-8")

    for secret in prohibited:
        assert secret not in manifest_text, f"Secret leaked in manifest: {secret}"
        assert secret not in marker_text, f"Secret leaked in marker: {secret}"


@skip_if_no_powershell
def test_14_secondary_path_traversal_prevention(
    fake_repo: Path, primary_root: Path, tmp_path: Path
) -> None:
    """TEST-14: Unsafe targets (relative, traversal, repo root, primary root) fail closed."""
    unsafe_targets = [
        ".\\relative_secondary",
        str(tmp_path / "foo" / ".." / "bar"),
        "D:\\Athena",
        "D:\\Athena_Backups",
    ]

    for target in unsafe_targets:
        cmd = [
            POWERSHELL_BIN,
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(REPLICATE_SCRIPT),
            "-PrimarySnapshotDir",
            str(primary_root),
            "-SecondaryTarget",
            target,
            "-MinFreeSpaceGB",
            "0",
        ]
        res = _run_cmd(cmd)
        assert res.returncode == 1, f"Target '{target}' was not rejected!"
        assert "Path safety violation" in res.stderr


@skip_if_no_powershell
def test_15_insufficient_secondary_space_fails_closed(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-15: Secondary replication fails closed when free space requirement is not met."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "999999",  # Impossible space requirement
    ]
    res = _run_cmd(cmd)
    assert res.returncode == 1
    assert "Insufficient disk space on secondary target drive" in res.stderr
    assert "SECONDARY_UNAVAILABLE" in res.stdout


@skip_if_no_powershell
def test_16_corrupted_secondary_manifest_is_ignored(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-16: Snapshot with corrupted manifest.json is rejected and omitted from valid retention count."""
    corrupt_snap = secondary_root / "snapshots" / "ATHENA_BACKUP_CORRUPT"
    corrupt_snap.mkdir(parents=True, exist_ok=True)
    (corrupt_snap / "manifest.json").write_text("{CORRUPTED_INVALID_JSON", encoding="utf-8")
    (corrupt_snap / ".replication_complete").write_text('{"backup_id": "CORRUPT"}', encoding="utf-8")

    # Status check should ignore corrupted snapshot
    cmd_status = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-SecondaryTarget",
        str(secondary_root),
        "-CheckStatusOnly",
        "-MinFreeSpaceGB",
        "0",
    ]
    res_status = _run_cmd(cmd_status)
    assert res_status.returncode == 0
    assert "No valid secondary snapshots found" in res_status.stdout


@skip_if_no_powershell
def test_17_full_disaster_recovery_from_secondary_snapshot(
    fake_repo: Path, primary_root: Path, secondary_root: Path, tmp_path: Path
) -> None:
    """TEST-17: Full disaster recovery restores repository exclusively from secondary snapshot."""
    # 1. Complete primary backup and secondary replication
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd).returncode == 0

    # 2. Simulate complete destruction of primary repo and primary backup
    shutil.rmtree(fake_repo)
    shutil.rmtree(primary_root)

    # 3. Restore exclusively from secondary storage
    restore_dest = tmp_path / "recovered_athena"
    cmd_restore = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(RESTORE_SCRIPT),
        "-BackupRoot",
        str(secondary_root),
        "-FromSecondary",
        "-Destination",
        str(restore_dest),
    ]
    res_restore = _run_cmd(cmd_restore)
    assert res_restore.returncode == 0, f"Disaster restore failed: {res_restore.stderr}\n{res_restore.stdout}"
    assert "RESTORE COMPLETED SUCCESSFULLY" in res_restore.stdout

    # 4. Verify authoritative files exist and match expected content
    assert (restore_dest / "datasets" / "forex" / "EURUSD" / "raw" / "EURUSD_1D.csv").is_file()
    assert (restore_dest / "artifacts" / "catalog" / "registry.json").is_file()
    assert (restore_dest / "artifacts" / "campaigns" / "CMP_01" / "ledger.jsonl").is_file()
    assert (restore_dest / "pyproject.toml").is_file()

    # 5. Verify secrets were NOT restored
    assert not (restore_dest / ".env").exists()
    assert not (restore_dest / "secret.key").exists()


@skip_if_no_powershell
def test_18_orphan_staging_cleanup_threshold_and_protection(
    secondary_root: Path,
) -> None:
    """TEST-18: Staging older than 2 hours is purged, staging younger than 2 hours is preserved, and published snapshots are never removed."""
    # 1. Setup published snapshot in snapshots/
    pub_snap = secondary_root / "snapshots" / "ATHENA_BACKUP_PUBLISHED"
    pub_snap.mkdir(parents=True, exist_ok=True)
    (pub_snap / "manifest.json").write_text('{"verification_status": "VALIDATED"}', encoding="utf-8")
    (pub_snap / ".replication_complete").write_text('{"backup_id": "PUBLISHED"}', encoding="utf-8")

    # 2. Setup orphaned staging directory older than 2 hours (3 hours ago)
    staging_old = secondary_root / ".staging" / "ATHENA_BACKUP_OLD"
    staging_old.mkdir(parents=True, exist_ok=True)
    (staging_old / "partial.txt").write_text("old staging data", encoding="utf-8")
    past_3h = time.time() - (3 * 3600)
    os.utime(staging_old, (past_3h, past_3h))

    # 3. Setup recent staging directory younger than 2 hours (30 minutes ago)
    staging_recent = secondary_root / ".staging" / "ATHENA_BACKUP_RECENT"
    staging_recent.mkdir(parents=True, exist_ok=True)
    (staging_recent / "partial.txt").write_text("recent staging data", encoding="utf-8")
    past_30m = time.time() - 1800
    os.utime(staging_recent, (past_30m, past_30m))

    # 4. Run replicate_athena_backup.ps1 with -CheckStatusOnly
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(REPLICATE_SCRIPT),
        "-SecondaryTarget",
        str(secondary_root),
        "-CheckStatusOnly",
        "-MinFreeSpaceGB",
        "0",
    ]
    res = _run_cmd(cmd)
    assert res.returncode == 0

    # 5. Verify staging older than 2 hours is purged
    assert not staging_old.exists(), "Orphan staging older than 2 hours was not purged!"

    # 6. Verify staging younger than 2 hours is preserved
    assert staging_recent.exists(), "Staging younger than 2 hours was erroneously purged!"

    # 7. Verify published snapshot is completely untouched
    assert pub_snap.exists(), "Published snapshot was erroneously purged by orphan cleanup!"
    assert (pub_snap / ".replication_complete").is_file()


@skip_if_no_powershell
def test_19_primary_success_secondary_space_failure_decoupling(
    fake_repo: Path, primary_root: Path, secondary_root: Path
) -> None:
    """TEST-19: Primary backup succeeds and is preserved when secondary replication fails due to space safeguard."""
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
        "-EnableSecondaryReplication",
        "-SecondaryTarget",
        str(secondary_root),
        "-SecondaryMinFreeSpaceGB",
        "999999",  # Triggers space safeguard failure on secondary
    ]
    res = _run_cmd(cmd)
    # Secondary failure must be surfaced via non-zero returncode
    assert res.returncode != 0
    assert "Insufficient disk space on secondary target drive" in res.stderr

    # Primary snapshot MUST be preserved and in VALIDATED state
    p_snaps = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    assert len(p_snaps) == 1, "Primary backup was unexpectedly rolled back or deleted!"
    manifest = json.loads((p_snaps[0] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["verification_status"] == "VALIDATED"

    # Secondary snapshots MUST not contain any published snapshot
    sec_snaps_dir = secondary_root / "snapshots"
    if sec_snaps_dir.exists():
        s_snaps = list(sec_snaps_dir.glob("ATHENA_BACKUP_*"))
        assert len(s_snaps) == 0


@skip_if_no_powershell
def test_20_restore_staging_isolation_preserves_destination_on_failure(
    fake_repo: Path, primary_root: Path, tmp_path: Path
) -> None:
    """TEST-20: Restore engine stages restoration into temporary directory; destination is preserved on integrity failure."""
    # 1. Create a valid backup snapshot
    cmd = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(BACKUP_SCRIPT),
        "-RepoRoot",
        str(fake_repo),
        "-BackupRoot",
        str(primary_root),
        "-MinFreeSpaceGB",
        "0",
    ]
    assert _run_cmd(cmd).returncode == 0

    # 2. Corrupt one of the archives
    p_snaps = list((primary_root / "snapshots").glob("ATHENA_BACKUP_*"))
    arch_file = p_snaps[0] / "archives" / "datasets.zip"
    arch_file.write_bytes(b"CORRUPTED_ZIP_BYTES")

    # 3. Destination directory with existing content
    dest_dir = tmp_path / "protected_destination"
    dest_dir.mkdir(parents=True, exist_ok=True)
    sentinel = dest_dir / "sentinel.txt"
    sentinel.write_text("pre-existing uncorrupted file", encoding="utf-8")

    # 4. Attempt restore
    cmd_rest = [
        POWERSHELL_BIN,
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(RESTORE_SCRIPT),
        "-BackupRoot",
        str(primary_root),
        "-Destination",
        str(dest_dir),
    ]
    res_rest = _run_cmd(cmd_rest)
    assert res_rest.returncode != 0

    # 5. Destination sentinel file MUST still exist and destination must not have partial files
    assert sentinel.is_file()
    assert sentinel.read_text(encoding="utf-8") == "pre-existing uncorrupted file"
    assert not (dest_dir / "datasets").exists(), "Partial files leaked into destination on restore failure!"
