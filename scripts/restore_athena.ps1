<#
.SYNOPSIS
    ATHENA Production Restore & Verification Engine (DEPLOY-02.4 & ENG-31)
    Verifies and restores ATHENA authoritative research snapshots from primary or secondary storage.

.DESCRIPTION
    Validates manifest and SHA256 checksums before extracting snapshots.
    Supports primary storage snapshots as well as offsite secondary snapshots.
    When restoring from secondary storage (-FromSecondary), strictly validates the publication invariant
    including .replication_complete marker existence, manifest hash consistency, and archive integrity.
    Defaults to conservative restoration into an isolated destination directory.
    Destructive overwrite requires explicit -Force flag.

.PARAMETER BackupRoot
    Root backup storage directory (Default: D:\Athena_Backups or a secondary backup root).

.PARAMETER SnapshotId
    ID of snapshot to verify/restore. If omitted, targets the latest valid snapshot.

.PARAMETER Destination
    Target directory for restored files. Required unless -VerifyOnly is specified.

.PARAMETER VerifyOnly
    Switch to run SHA256 manifest integrity verification without extracting files.

.PARAMETER FromSecondary
    Switch indicating the target backup root is a secondary/offsite storage directory.
    Strictly enforces publication invariant requirements (including .replication_complete marker).

.PARAMETER Force
    Switch required to allow restoration directly into a live repository directory.

.EXAMPLE
    # Verify snapshot integrity without restoring:
    .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -VerifyOnly

    # Restore snapshot into isolated test directory:
    .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -Destination "D:\Athena_TestRestore"

    # Restore from secondary storage:
    .\scripts\restore_athena.ps1 -BackupRoot "E:\Athena_Backups" -FromSecondary -Destination "D:\Athena_TestRestore"
#>

[CmdletBinding()]
param (
    [string]$BackupRoot = "D:\Athena_Backups",
    [string]$SnapshotId = "",
    [string]$Destination = "",
    [switch]$VerifyOnly,
    [switch]$FromSecondary,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

# Helper: SHA256 Hash
function Get-FileSHA256 ([string]$filePath) {
    if (-not (Test-Path $filePath)) { return "" }
    $stream = [System.IO.File]::OpenRead($filePath)
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $hashBytes = $sha256.ComputeHash($stream)
    $stream.Close()
    return ([System.BitConverter]::ToString($hashBytes)).Replace("-", "").ToLowerInvariant()
}

$snapshotsParent = Join-Path $BackupRoot "snapshots"
if (-not (Test-Path $snapshotsParent)) {
    [Console]::Error.WriteLine("Backup snapshots directory not found: $snapshotsParent")
    exit 1
}

# Resolve Snapshot ID
if ([string]::IsNullOrWhiteSpace($SnapshotId)) {
    $latest = Get-ChildItem -Path $snapshotsParent -Directory | Where-Object {
        $mPath = Join-Path $_.FullName "manifest.json"
        $cPath = Join-Path $_.FullName ".replication_complete"
        if (-not (Test-Path $mPath)) { return $false }
        if ($FromSecondary -and -not (Test-Path $cPath)) { return $false }
        return $true
    } | Sort-Object CreationTime -Descending | Select-Object -First 1

    if ($null -eq $latest) {
        [Console]::Error.WriteLine("No valid backup snapshots found in $snapshotsParent")
        exit 1
    }
    $SnapshotId = $latest.Name
}

$snapshotDir = Join-Path $snapshotsParent $SnapshotId
$manifestPath = Join-Path $snapshotDir "manifest.json"

Write-Host "=========================================="
Write-Host " ATHENA RESTORE & VERIFICATION ENGINE"
Write-Host "=========================================="
Write-Host "Target Snapshot : $SnapshotId"
Write-Host "Snapshot Dir    : $snapshotDir"
Write-Host "Storage Mode    : $(if ($FromSecondary) { 'SECONDARY / OFFSITE' } else { 'PRIMARY / LOCAL' })"

if (-not (Test-Path $manifestPath)) {
    [Console]::Error.WriteLine("CRITICAL: Manifest file missing for snapshot $SnapshotId at $manifestPath. Restore aborted.")
    exit 1
}

# Secondary Publication Invariant Validation
$completionMarkerPath = Join-Path $snapshotDir ".replication_complete"
$hasCompletionMarker = Test-Path $completionMarkerPath

if ($FromSecondary) {
    Write-Host "--> Enforcing secondary publication invariant (-FromSecondary)..."
    if (-not $hasCompletionMarker) {
        [Console]::Error.WriteLine("CRITICAL: Secondary replication completion marker (.replication_complete) missing for snapshot $SnapshotId. Secondary snapshot is incomplete or invalid. Restore aborted.")
        exit 1
    }
}

if ($hasCompletionMarker) {
    Write-Host "--> Validating secondary replication completion marker..."
    try {
        $markerRaw = [System.IO.File]::ReadAllText($completionMarkerPath, [System.Text.Encoding]::UTF8)
        $marker = $markerRaw | ConvertFrom-Json

        if ([string]::IsNullOrWhiteSpace($marker.backup_id)) {
            [Console]::Error.WriteLine("CRITICAL: Completion marker missing backup_id for snapshot $SnapshotId. Restore aborted.")
            exit 1
        }

        # Check manifest SHA256 recorded in marker matches physical manifest.json
        $actualManifestSha = Get-FileSHA256 $manifestPath
        if ($marker.manifest_sha256 -ne $actualManifestSha) {
            [Console]::Error.WriteLine("CRITICAL CORRUPTION: Manifest SHA256 mismatch against .replication_complete! Expected: $($marker.manifest_sha256), Actual: $actualManifestSha. Restore aborted.")
            exit 1
        }
        Write-Host "  [OK] Secondary completion marker verified (Replication Agent: $($marker.replication_agent))."
    } catch {
        [Console]::Error.WriteLine("CRITICAL: Failed to parse or validate .replication_complete marker: $_. Restore aborted.")
        exit 1
    }
}

# Load Manifest
$manifestRaw = [System.IO.File]::ReadAllText($manifestPath, [System.Text.Encoding]::UTF8)
$manifest = $manifestRaw | ConvertFrom-Json

Write-Host "Created UTC     : $($manifest.created_at_utc)"
Write-Host "Git Commit      : $($manifest.git_commit)"
Write-Host "ATHENA Version  : $($manifest.athena_version)"
Write-Host "Status          : $($manifest.verification_status)"

if ($manifest.verification_status -ne "VALIDATED") {
    [Console]::Error.WriteLine("CRITICAL: Snapshot manifest verification_status is '$($manifest.verification_status)' (expected 'VALIDATED'). Restore aborted.")
    exit 1
}

# 1. Pre-Extraction Integrity Check
Write-Host "--> Verifying snapshot archive integrity against manifest..."

$archiveDir = Join-Path $snapshotDir "archives"
$archiveInventory = $manifest.archive_inventory

if ($null -eq $archiveInventory) {
    [Console]::Error.WriteLine("Manifest missing archive_inventory. Restore aborted.")
    exit 1
}

foreach ($prop in $archiveInventory.psobject.Properties) {
    $archName = $prop.Name
    $archMeta = $prop.Value
    $archPath = Join-Path $archiveDir $archName

    if (-not (Test-Path $archPath)) {
        [Console]::Error.WriteLine("CRITICAL: Backup archive $archName missing at $archPath. Restore aborted.")
        exit 1
    }

    $archItem = Get-Item $archPath -ErrorAction SilentlyContinue
    if ($null -eq $archItem -or $archItem.Length -le 0) {
        [Console]::Error.WriteLine("CRITICAL: Backup archive $archName is empty (zero bytes) at $archPath. Restore aborted.")
        exit 1
    }

    $actualHash = Get-FileSHA256 $archPath
    $expectedHash = $archMeta.sha256
    if ($actualHash -ne $expectedHash) {
        [Console]::Error.WriteLine("CRITICAL CORRUPTION: SHA256 mismatch for archive $archName! Expected: $expectedHash, Actual: $actualHash. Restore aborted.")
        exit 1
    }
    Write-Host "  [OK] Archive $archName SHA256 verified."
}

if ($VerifyOnly) {
    $sourceMb = [math]::round($manifest.total_source_bytes / 1MB, 2)
    $propCount = ($manifest.file_inventory.psobject.Properties | Measure-Object).Count
    Write-Host "=========================================="
    Write-Host " VERIFICATION SUCCESSFUL - SNAPSHOT INTACT"
    Write-Host " File Count : $propCount"
    Write-Host " Source MB  : $sourceMb"
    Write-Host "=========================================="
    exit 0
}

# Require Destination for Restore
if ([string]::IsNullOrWhiteSpace($Destination)) {
    [Console]::Error.WriteLine("Destination directory (-Destination) is required for extraction when -VerifyOnly is not set.")
    exit 1
}

# Safeguard against accidental live overwrite
$destResolved = (New-Item -ItemType Directory -Path $Destination -Force).FullName
if ((Test-Path "D:\Athena") -and $destResolved.Equals((Resolve-Path "D:\Athena").Path, [StringComparison]::OrdinalIgnoreCase)) {
    if (-not $Force) {
        [Console]::Error.WriteLine("DESTRUCTIVE SAFETY ERROR: Restoring directly into live repository 'D:\Athena' requires explicit -Force flag.")
        exit 1
    }
}

$parentDest = Split-Path -Parent $destResolved
$restoreStaging = $null
if (-not [string]::IsNullOrWhiteSpace($parentDest) -and (Test-Path $parentDest)) {
    $restoreStaging = Join-Path $parentDest (".restore_staging_" + [Guid]::NewGuid().ToString("N"))
} else {
    $restoreStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("athena_restore_staging_" + [Guid]::NewGuid().ToString("N"))
}
New-Item -ItemType Directory -Path $restoreStaging -Force | Out-Null

try {
    Write-Host "--> Extracting archives to temporary restore staging: $restoreStaging"

    foreach ($prop in $archiveInventory.psobject.Properties) {
        $archName = $prop.Name
        $archPath = Join-Path $archiveDir $archName
        Write-Host "--> Unpacking $archName to staging..."
        Expand-Archive -Path $archPath -DestinationPath $restoreStaging -Force
    }

    # 2. Post-Extraction Integrity Verification
    Write-Host "--> Performing post-extraction SHA256 verification against file inventory..."
    $fileInventory = $manifest.file_inventory
    $mismatchCount = 0
    $verifiedCount = 0

    foreach ($prop in $fileInventory.psobject.Properties) {
        $relPath = $prop.Name
        $fileMeta = $prop.Value
        $extractedFile = Join-Path $restoreStaging $relPath

        if (-not (Test-Path $extractedFile)) {
            Write-Host "  [FAIL] Missing extracted file: $relPath"
            $mismatchCount++
            continue
        }

        $actualHash = Get-FileSHA256 $extractedFile
        $expectedHash = $fileMeta.sha256
        if ($actualHash -ne $expectedHash) {
            Write-Host "  [FAIL] SHA256 mismatch for $relPath! Expected: $expectedHash, Actual: $actualHash"
            $mismatchCount++
        } else {
            $verifiedCount++
        }
    }

    if ($mismatchCount -gt 0) {
        [Console]::Error.WriteLine("RESTORE VERIFICATION FAILED: $mismatchCount files missing or corrupted post-extraction. Target destination was preserved unmodified.")
        exit 1
    }

    # 3. Safe Promotion from Staging to Destination
    Write-Host "--> Verification passed. Promoting files to final destination: $destResolved"
    Get-ChildItem -Path $restoreStaging -Force | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination $destResolved -Recurse -Force
    }
} finally {
    if ($null -ne $restoreStaging -and (Test-Path $restoreStaging)) {
        Remove-Item -Recurse -Force $restoreStaging -ErrorAction SilentlyContinue
    }
}

Write-Host "=========================================="
Write-Host " RESTORE COMPLETED SUCCESSFULLY"
Write-Host " Restored To  : $destResolved"
Write-Host " Verified     : $verifiedCount files"
Write-Host "=========================================="
exit 0
