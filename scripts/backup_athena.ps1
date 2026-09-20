<#
.SYNOPSIS
    ATHENA Production Backup Engine (DEPLOY-02.4 & ENG-31)
    Performs atomic, byte-preserving local backups of ATHENA's authoritative research state
    with optional offsite secondary replication.

.DESCRIPTION
    Backs up raw datasets, dataset registries, experiment records, campaign ledgers,
    knowledge graphs, and configuration templates into D:\Athena_Backups\.
    Uses a 2-phase staging and atomic move pattern with full SHA256 manifest verification.
    Optionally replicates verified snapshots to secondary storage via ENG-31 replication engine.

.PARAMETER RepoRoot
    Path to ATHENA repository root (Default: D:\Athena).

.PARAMETER BackupRoot
    Path to root backup storage directory (Default: D:\Athena_Backups).

.PARAMETER RetentionCount
    Maximum number of valid primary snapshots to retain (Default: 7).

.PARAMETER MinFreeSpaceGB
    Minimum free disk space required on backup target drive in GB (Default: 2.0).
    Can be explicitly set to 0 in isolated test environments to bypass disk checks.

.PARAMETER EnableSecondaryReplication
    Switch to trigger automated replication of the verified primary snapshot to secondary storage.
    Default: False (disabled by default).

.PARAMETER SecondaryTarget
    Root secondary storage directory (e.g. E:\Athena_Backups or a mounted USB/NVMe directory).

.PARAMETER SecondaryRetentionCount
    Maximum number of valid snapshots to retain on secondary storage (Default: 3).

.PARAMETER SecondaryMinFreeSpaceGB
    Minimum free disk space required on secondary target drive in GB (Default: 5.0).
    Can be explicitly set to 0 in isolated test environments.

.EXAMPLE
    .\scripts\backup_athena.ps1 -RepoRoot "D:\Athena" -BackupRoot "D:\Athena_Backups"

.EXAMPLE
    .\scripts\backup_athena.ps1 -EnableSecondaryReplication -SecondaryTarget "E:\Athena_Backups"
#>

[CmdletBinding()]
param (
    [string]$RepoRoot = "D:\Athena",
    [string]$BackupRoot = "D:\Athena_Backups",
    [int]$RetentionCount = 7,
    [double]$MinFreeSpaceGB = 2.0,
    [switch]$EnableSecondaryReplication,
    [string]$SecondaryTarget = "",
    [int]$SecondaryRetentionCount = 3,
    [double]$SecondaryMinFreeSpaceGB = 5.0
)

$ErrorActionPreference = "Stop"

# UTF-8 without BOM encoding helper
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# Helper: Structured Event Emitter
function Emit-BackupEvent ([hashtable]$eventData) {
    if (-not $eventData.ContainsKey("timestamp_utc")) {
        $eventData["timestamp_utc"] = [DateTime]::UtcNow.ToString("o")
    }
    $json = $eventData | ConvertTo-Json -Compress
    Write-Host "[ATHENA_EVENT] $json"
}

# Helper: SHA256 Hash
function Get-FileSHA256 ([string]$filePath) {
    $stream = [System.IO.File]::OpenRead($filePath)
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $hashBytes = $sha256.ComputeHash($stream)
    $stream.Close()
    return ([System.BitConverter]::ToString($hashBytes)).Replace("-", "").ToLowerInvariant()
}

# Global Concurrency Mutex Management (Global\ATHENA_BACKUP_ENGINE_MUTEX)
$mutex = $null
$mutexAcquired = $false

try {
    $mutex = New-Object System.Threading.Mutex($false, "Global\ATHENA_BACKUP_ENGINE_MUTEX")
    try {
        $mutexAcquired = $mutex.WaitOne(5000)
    } catch [System.Threading.AbandonedMutexException] {
        $mutexAcquired = $true
        Write-Warning "Global backup mutex was abandoned by a prior process; lock acquired safely."
    }

    if (-not $mutexAcquired) {
        Emit-BackupEvent @{
            "event" = "concurrency_lock_failed"
            "state" = "CONCURRENCY_LOCK_FAILED"
            "error" = "Could not acquire Global\ATHENA_BACKUP_ENGINE_MUTEX within 5000ms"
        }
        [Console]::Error.WriteLine("Concurrency lock failure: Another backup or replication process is currently active.")
        exit 2
    }
} catch {
    if (-not $mutexAcquired) {
        [Console]::Error.WriteLine("Mutex acquisition error: $_")
        exit 2
    }
}

try {
    # Ensure absolute paths
    if (-not (Test-Path $RepoRoot)) {
        Emit-BackupEvent @{
            "event" = "primary_backup_failed"
            "state" = "PRIMARY_BACKUP_FAILED"
            "error" = "Repository root path does not exist: $RepoRoot"
        }
        [Console]::Error.WriteLine("Repository root path does not exist: $RepoRoot")
        exit 1
    }
    $RepoRoot = (Resolve-Path $RepoRoot).Path

    # Disk Space Safeguard (Require at least $MinFreeSpaceGB GB free on target drive)
    if ($MinFreeSpaceGB -gt 0) {
        $minFreeBytes = [int64]($MinFreeSpaceGB * 1GB)
        $backupDrive = (Get-Item $BackupRoot -ErrorAction SilentlyContinue).PSDrive
        if ($null -eq $backupDrive) {
            $driveLetter = [System.IO.Path]::GetPathRoot($BackupRoot).Substring(0, 1)
            $backupDrive = Get-PSDrive $driveLetter -ErrorAction SilentlyContinue
        }
        if ($null -ne $backupDrive -and $backupDrive.Free -lt $minFreeBytes) {
            $freeMb = [math]::round($backupDrive.Free / 1MB, 2)
            Emit-BackupEvent @{
                "event" = "primary_backup_failed"
                "state" = "PRIMARY_BACKUP_FAILED"
                "error" = "Insufficient disk space on backup target drive. Required: $MinFreeSpaceGB GB, Available: $freeMb MB"
            }
            [Console]::Error.WriteLine("Insufficient disk space on backup target drive. Required: $MinFreeSpaceGB GB, Available: $freeMb MB")
            exit 1
        }
    }

    # Timestamp and Backup ID
    $utcNow = [DateTime]::UtcNow
    $timestampStr = $utcNow.ToString("yyyyMMdd_HHmmss")
    $randomSuffix = -join ((48..57) + (97..102) | Get-Random -Count 6 | ForEach-Object { [char]$_ })
    $backupId = "ATHENA_BACKUP_" + $timestampStr + "_" + $randomSuffix

    $stagingRoot = Join-Path $BackupRoot ".staging"
    $stagingDir = Join-Path $stagingRoot $backupId
    $snapshotDir = Join-Path (Join-Path $BackupRoot "snapshots") $backupId

    Emit-BackupEvent @{
        "event" = "primary_backup_started"
        "state" = "PRIMARY_BACKUP_IN_PROGRESS"
        "backup_id" = $backupId
        "repo_root" = $RepoRoot
        "backup_root" = $BackupRoot
    }

    Write-Host "=========================================="
    Write-Host " ATHENA BACKUP ENGINE - DEPLOY-02.4"
    Write-Host "=========================================="
    Write-Host "Backup ID     : $backupId"
    Write-Host "Source Repo   : $RepoRoot"
    Write-Host "Backup Root   : $BackupRoot"
    Write-Host "Staging Dir   : $stagingDir"

    # Initialize Staging Directory
    if (Test-Path $stagingDir) { Remove-Item -Recurse -Force $stagingDir }
    New-Item -ItemType Directory -Path $stagingDir -Force | Out-Null

    # Git Commit Hash
    $gitCommit = "unknown"
    try {
        $gitCommit = (git -C $RepoRoot rev-parse HEAD 2>$null).Trim()
    } catch {
        $gitCommit = "uncommitted"
    }

    # Secret & Excluded Regex Patterns
    $excludedRegex = '(\.env$|\.env\..*|\.key$|\.pem$|\.venv|\.git/|\.git\\|\.mypy_cache|\.pytest_cache|\.ruff_cache|\.hypothesis|tmp_pytest|logs/|logs\\|\.log$|.*tunnel_secret.*|\.secret$)'

    # 1. Collect Source Inventory
    Write-Host "--> Scanning authoritative source files..."
    $fileInventory = @{}
    $totalSourceBytes = 0

    $allItems = Get-ChildItem -Path $RepoRoot -Recurse -File -Force -ErrorAction SilentlyContinue

    foreach ($item in $allItems) {
        $relPath = $item.FullName.Substring($RepoRoot.Length).TrimStart("\", "/")
        $normalizedRelPath = $relPath.Replace("\", "/")

        # Check secret / excluded rules
        if ($normalizedRelPath -match $excludedRegex -and $normalizedRelPath -ne ".env.example") {
            continue
        }

        # Match against inclusions
        $isIncluded = $false
        if ($normalizedRelPath -eq ".env.example" -or $normalizedRelPath -eq "pyproject.toml" -or $normalizedRelPath -eq "docker-compose.yml" -or $normalizedRelPath -eq "Dockerfile") {
            $isIncluded = $true
        } elseif ($normalizedRelPath.StartsWith("datasets/") -or $normalizedRelPath.StartsWith("artifacts/")) {
            $isIncluded = $true
        }

        if ($isIncluded) {
            $hash = Get-FileSHA256 $item.FullName
            $size = $item.Length
            $mtime = $item.LastWriteTimeUtc.ToString("o")

            $fileInventory[$normalizedRelPath] = @{
                "sha256" = $hash
                "size_bytes" = $size
                "mtime_utc" = $mtime
            }
            $totalSourceBytes += $size
        }
    }

    $sourceMb = [math]::round($totalSourceBytes / 1MB, 2)
    $fileCount = $fileInventory.Count
    Write-Host "--> Authoritative files identified: $fileCount files, $sourceMb MB total"

    if ($fileCount -eq 0) {
        Emit-BackupEvent @{
            "event" = "primary_backup_failed"
            "state" = "PRIMARY_BACKUP_FAILED"
            "error" = "No authoritative source files found in $RepoRoot"
        }
        [Console]::Error.WriteLine("No authoritative source files found in $RepoRoot. Failing backup.")
        exit 1
    }

    # 2. Stage Archives
    $dataStaging = Join-Path $stagingDir "data"
    New-Item -ItemType Directory -Path $dataStaging -Force | Out-Null

    foreach ($relPath in $fileInventory.Keys) {
        $srcFile = Join-Path $RepoRoot $relPath
        $destFile = Join-Path $dataStaging $relPath
        $destDir = [System.IO.Path]::GetDirectoryName($destFile)
        if (-not (Test-Path $destDir)) { New-Item -ItemType Directory -Path $destDir -Force | Out-Null }
        Copy-Item -Path $srcFile -Destination $destFile -Force
    }

    # 3. Create Compressed Archives in Staging
    $archiveDir = Join-Path $stagingDir "archives"
    New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null

    $archiveInventory = @{}
    $totalBackupBytes = 0

    # A. Datasets Archive
    $datasetStagingPath = Join-Path $dataStaging "datasets"
    if (Test-Path $datasetStagingPath) {
        $datasetZip = Join-Path $archiveDir "datasets.zip"
        Compress-Archive -Path $datasetStagingPath -DestinationPath $datasetZip -CompressionLevel Optimal -Force
        $zipHash = Get-FileSHA256 $datasetZip
        $zipSize = (Get-Item $datasetZip).Length
        $archiveInventory["datasets.zip"] = @{ "sha256" = $zipHash; "size_bytes" = $zipSize }
        $totalBackupBytes += $zipSize
    }

    # B. Artifacts Archive
    $artifactsStagingPath = Join-Path $dataStaging "artifacts"
    if (Test-Path $artifactsStagingPath) {
        $artifactsZip = Join-Path $archiveDir "artifacts.zip"
        Compress-Archive -Path $artifactsStagingPath -DestinationPath $artifactsZip -CompressionLevel Optimal -Force
        $zipHash = Get-FileSHA256 $artifactsZip
        $zipSize = (Get-Item $artifactsZip).Length
        $archiveInventory["artifacts.zip"] = @{ "sha256" = $zipHash; "size_bytes" = $zipSize }
        $totalBackupBytes += $zipSize
    }

    # C. Config Templates Archive
    $rootFiles = Get-ChildItem -Path $dataStaging -File -Force
    if ($rootFiles.Count -gt 0) {
        $configZip = Join-Path $archiveDir "config.zip"
        Compress-Archive -Path $rootFiles.FullName -DestinationPath $configZip -CompressionLevel Optimal -Force
        $zipHash = Get-FileSHA256 $configZip
        $zipSize = (Get-Item $configZip).Length
        $archiveInventory["config.zip"] = @{ "sha256" = $zipHash; "size_bytes" = $zipSize }
        $totalBackupBytes += $zipSize
    }

    # Clean staging raw data folder to save space
    Remove-Item -Recurse -Force $dataStaging

    # 4. Generate & Write Manifest (UTF-8 WITHOUT BOM)
    $manifestData = @{
        "backup_id" = $backupId
        "created_at_utc" = $utcNow.ToString("o")
        "athena_version" = "2.0.0"
        "git_commit" = $gitCommit
        "source_repo" = $RepoRoot
        "total_source_bytes" = $totalSourceBytes
        "total_backup_bytes" = $totalBackupBytes
        "included_categories" = @("raw_datasets", "dataset_registry", "experiment_catalog", "campaign_state", "knowledge_graph", "configuration_templates")
        "excluded_categories" = @("virtualenvs", "caches", "secrets", "logs", "temp_files")
        "archive_inventory" = $archiveInventory
        "file_inventory" = $fileInventory
        "verification_status" = "STAGING_VERIFY"
    }

    $manifestPath = Join-Path $stagingDir "manifest.json"
    $manifestJson = $manifestData | ConvertTo-Json -Depth 10
    [System.IO.File]::WriteAllText($manifestPath, $manifestJson, $utf8NoBom)

    # 5. Verification Phase Before Finalization
    Write-Host "--> Verifying staged backup archives and manifest..."

    if (-not (Test-Path $manifestPath)) {
        [Console]::Error.WriteLine("Manifest file missing in staging directory.")
        exit 1
    }

    foreach ($archName in $archiveInventory.Keys) {
        $archPath = Join-Path $archiveDir $archName
        if (-not (Test-Path $archPath)) {
            [Console]::Error.WriteLine("Archive file missing: $archPath")
            exit 1
        }
        $actualHash = Get-FileSHA256 $archPath
        $expectedHash = $archiveInventory[$archName]["sha256"]
        if ($actualHash -ne $expectedHash) {
            [Console]::Error.WriteLine("Archive SHA256 mismatch for $archName. Expected: $expectedHash, Actual: $actualHash")
            exit 1
        }
    }

    # Update verification status to VALIDATED
    $manifestData["verification_status"] = "VALIDATED"
    $manifestJson = $manifestData | ConvertTo-Json -Depth 10
    [System.IO.File]::WriteAllText($manifestPath, $manifestJson, $utf8NoBom)

    # 6. Atomic Finalization
    $snapshotsParent = Join-Path $BackupRoot "snapshots"
    if (-not (Test-Path $snapshotsParent)) { New-Item -ItemType Directory -Path $snapshotsParent -Force | Out-Null }

    Write-Host "--> Atomically moving staging directory to final snapshot location..."
    Move-Item -Path $stagingDir -Destination $snapshotDir -Force

    Emit-BackupEvent @{
        "event" = "primary_backup_verified"
        "state" = "PRIMARY_BACKUP_VERIFIED"
        "backup_id" = $backupId
        "snapshot_path" = $snapshotDir
    }

    # 7. Retention Enforcement
    Write-Host "--> Enforcing snapshot retention policy..."
    $validSnapshots = Get-ChildItem -Path $snapshotsParent -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "manifest.json")
    } | Sort-Object CreationTime -Descending

    if ($validSnapshots.Count -gt $RetentionCount) {
        $toDelete = $validSnapshots | Select-Object -Skip $RetentionCount
        foreach ($snap in $toDelete) {
            $currentValid = (Get-ChildItem -Path $snapshotsParent -Directory | Where-Object { Test-Path (Join-Path $_.FullName "manifest.json") }).Count
            if ($currentValid -gt 1) {
                $snapName = $snap.Name
                Write-Host "--> Pruning old snapshot: $snapName"
                Remove-Item -Recurse -Force $snap.FullName
            }
        }
    }

    $backupMb = [math]::round($totalBackupBytes / 1MB, 2)
    Write-Host "=========================================="
    Write-Host " PRIMARY BACKUP COMPLETED SUCCESSFULLY"
    Write-Host " Snapshot Path : $snapshotDir"
    Write-Host " Backup Size   : $backupMb MB"
    Write-Host "=========================================="

    # 8. Secondary Replication Integration (ENG-31)
    if (-not $EnableSecondaryReplication) {
        Emit-BackupEvent @{
            "event" = "secondary_disabled"
            "state" = "SECONDARY_DISABLED"
            "backup_id" = $backupId
            "message" = "Secondary replication is disabled by default."
        }
        Write-Host "--> Secondary replication is DISABLED (Default). Local primary backup complete."
        exit 0
    } else {
        Write-Host "--> Secondary replication is ENABLED. Starting replication to $SecondaryTarget..."
        $repScript = Join-Path $PSScriptRoot "replicate_athena_backup.ps1"
        if (-not (Test-Path $repScript)) {
            Emit-BackupEvent @{
                "event" = "secondary_replication_failed"
                "state" = "SECONDARY_REPLICATION_FAILED"
                "backup_id" = $backupId
                "error" = "Replication script not found at $repScript"
            }
            [Console]::Error.WriteLine("Replication script not found: $repScript")
            exit 1
        }

        $repExitCode = 0
        try {
            & $repScript -PrimarySnapshotDir $snapshotDir `
                         -SecondaryTarget $SecondaryTarget `
                         -RetentionCount $SecondaryRetentionCount `
                         -MinFreeSpaceGB $SecondaryMinFreeSpaceGB `
                         -SkipMutex
            $repExitCode = $LASTEXITCODE
        } catch {
            Write-Host "--> Secondary replication error: $_"
            $repExitCode = 1
        }

        if ($repExitCode -ne 0) {
            Emit-BackupEvent @{
                "event" = "secondary_replication_failed"
                "state" = "SECONDARY_REPLICATION_FAILED"
                "backup_id" = $backupId
                "error" = "Secondary replication failed with exit code $repExitCode"
                "secondary_target" = $SecondaryTarget
            }
            Write-Host "=========================================="
            Write-Host " PRIMARY BACKUP VERIFIED, BUT SECONDARY REPLICATION FAILED."
            Write-Host " Primary Snapshot Intact: $snapshotDir"
            Write-Host "=========================================="
            [Console]::Error.WriteLine("Secondary replication failed with exit code $repExitCode.")
            exit $repExitCode
        }

        Write-Host "--> Primary backup and secondary replication both SUCCEEDED."
        exit 0
    }
} finally {
    if ($mutexAcquired -and $null -ne $mutex) {
        try {
            $mutex.ReleaseMutex()
        } catch {}
        $mutex.Dispose()
    }
}
