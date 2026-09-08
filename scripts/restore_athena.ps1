<#
.SYNOPSIS
    ATHENA Production Restore & Verification Engine (DEPLOY-02.4)
    Verifies and restores ATHENA authoritative research snapshots.

.DESCRIPTION
    Validates manifest and SHA256 checksums before extracting snapshots.
    Defaults to conservative restoration into an isolated destination directory.
    Destructive overwrite requires explicit -Force flag.

.PARAMETER BackupRoot
    Root backup storage directory (Default: D:\Athena_Backups).

.PARAMETER SnapshotId
    ID of snapshot to verify/restore. If omitted, targets the latest valid snapshot.

.PARAMETER Destination
    Target directory for restored files. Required unless -VerifyOnly is specified.

.PARAMETER VerifyOnly
    Switch to run SHA256 manifest integrity verification without extracting files.

.PARAMETER Force
    Switch required to allow restoration directly into a live repository directory.

.EXAMPLE
    # Verify snapshot integrity without restoring:
    .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -VerifyOnly

    # Restore snapshot into isolated test directory:
    .\scripts\restore_athena.ps1 -BackupRoot "D:\Athena_Backups" -Destination "D:\Athena_TestRestore"
#>

[CmdletBinding()]
param (
    [string]$BackupRoot = "D:\Athena_Backups",
    [string]$SnapshotId = "",
    [string]$Destination = "",
    [switch]$VerifyOnly,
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
    Write-Error "Backup snapshots directory not found: $snapshotsParent"
    exit 1
}

# Resolve Snapshot ID
if ([string]::IsNullOrWhiteSpace($SnapshotId)) {
    $latest = Get-ChildItem -Path $snapshotsParent -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "manifest.json")
    } | Sort-Object CreationTime -Descending | Select-Object -First 1

    if ($null -eq $latest) {
        Write-Error "No valid backup snapshots found in $snapshotsParent"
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

if (-not (Test-Path $manifestPath)) {
    Write-Error "CRITICAL: Manifest file missing for snapshot $SnapshotId at $manifestPath. Restore aborted."
    exit 1
}

# Load Manifest
$manifestRaw = [System.IO.File]::ReadAllText($manifestPath, [System.Text.Encoding]::UTF8)
$manifest = $manifestRaw | ConvertFrom-Json

Write-Host "Created UTC     : $($manifest.created_at_utc)"
Write-Host "Git Commit      : $($manifest.git_commit)"
Write-Host "ATHENA Version  : $($manifest.athena_version)"
Write-Host "Status          : $($manifest.verification_status)"

# 1. Pre-Extraction Integrity Check
Write-Host "--> Verifying snapshot archive integrity against manifest..."

$archiveDir = Join-Path $snapshotDir "archives"
$archiveInventory = $manifest.archive_inventory

if ($null -eq $archiveInventory) {
    Write-Error "Manifest missing archive_inventory. Restore aborted."
    exit 1
}

foreach ($prop in $archiveInventory.psobject.Properties) {
    $archName = $prop.Name
    $archMeta = $prop.Value
    $archPath = Join-Path $archiveDir $archName

    if (-not (Test-Path $archPath)) {
        Write-Error "CRITICAL: Backup archive $archName missing at $archPath. Restore aborted."
        exit 1
    }

    $actualHash = Get-FileSHA256 $archPath
    $expectedHash = $archMeta.sha256
    if ($actualHash -ne $expectedHash) {
        Write-Error "CRITICAL CORRUPTION: SHA256 mismatch for archive $archName! Expected: $expectedHash, Actual: $actualHash. Restore aborted."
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
    Write-Error "Destination directory (-Destination) is required for extraction when -VerifyOnly is not set."
    exit 1
}

# Safeguard against accidental live overwrite
$destResolved = (New-Item -ItemType Directory -Path $Destination -Force).FullName
if ((Test-Path "D:\Athena") -and $destResolved.Equals((Resolve-Path "D:\Athena").Path, [StringComparison]::OrdinalIgnoreCase)) {
    if (-not $Force) {
        Write-Error "DESTRUCTIVE SAFETY ERROR: Restoring directly into live repository 'D:\Athena' requires explicit -Force flag."
        exit 1
    }
}

Write-Host "--> Extracting archives to destination: $destResolved"

foreach ($prop in $archiveInventory.psobject.Properties) {
    $archName = $prop.Name
    $archPath = Join-Path $archiveDir $archName
    Write-Host "--> Unpacking $archName..."
    Expand-Archive -Path $archPath -DestinationPath $destResolved -Force
}

# 2. Post-Extraction Integrity Verification
Write-Host "--> Performing post-extraction SHA256 verification against file inventory..."
$fileInventory = $manifest.file_inventory
$mismatchCount = 0
$verifiedCount = 0

foreach ($prop in $fileInventory.psobject.Properties) {
    $relPath = $prop.Name
    $fileMeta = $prop.Value
    $extractedFile = Join-Path $destResolved $relPath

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
    Write-Error "RESTORE VERIFICATION FAILED: $mismatchCount files missing or corrupted post-extraction."
    exit 1
}

Write-Host "=========================================="
Write-Host " RESTORE COMPLETED SUCCESSFULLY"
Write-Host " Restored To  : $destResolved"
Write-Host " Verified     : $verifiedCount files"
Write-Host "=========================================="
exit 0
