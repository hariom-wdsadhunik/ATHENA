<#
.SYNOPSIS
    ATHENA Secondary Backup Replication Engine (ENG-31)
    Performs atomic, verified replication of authoritative primary backup snapshots to secondary storage.

.DESCRIPTION
    Replicates finalized, verified primary backup snapshots (datasets.zip, artifacts.zip, config.zip, manifest.json)
    from primary backup storage to an offsite/secondary storage target (e.g., external USB/NVMe or NAS).
    Enforces two-phase staging (<SecondaryTarget>\.staging\<backup_id>), direct SHA-256 integrity verification,
    atomic promotion to <SecondaryTarget>\snapshots\<backup_id>, completion marker generation (.replication_complete),
    bounded retention pruning (default 3), global concurrency locking, and orphaned staging cleanup.

.PARAMETER PrimarySnapshotDir
    Path to the finalized primary snapshot directory containing manifest.json and archives/.

.PARAMETER SecondaryTarget
    Root secondary storage directory (e.g. E:\Athena_Backups or an isolated test directory).

.PARAMETER RetentionCount
    Maximum number of valid secondary snapshots to retain (Default: 3).

.PARAMETER MinFreeSpaceGB
    Minimum free disk space required on the secondary storage drive in GB (Default: 5.0).
    Can be explicitly set to 0 in isolated test environments to bypass disk space checks.

.PARAMETER StaleThresholdHours
    Age threshold in hours beyond which a secondary snapshot is flagged as stale (Default: 48.0).

.PARAMETER CleanOrphanHours
    Age threshold in hours for purging abandoned .staging directories (Default: 2.0).

.PARAMETER SkipMutex
    Internal switch to bypass Global\ATHENA_BACKUP_ENGINE_MUTEX acquisition when already held by caller.

.PARAMETER CheckStatusOnly
    Switch to verify publication status and staleness of secondary snapshots without replicating a new snapshot.

.PARAMETER PassThru
    Switch to emit a structured JSON completion object to standard output.

.EXAMPLE
    .\scripts\replicate_athena_backup.ps1 -PrimarySnapshotDir "D:\Athena_Backups\snapshots\ATHENA_BACKUP_..." -SecondaryTarget "E:\Athena_Backups"
#>

[CmdletBinding()]
param (
    [string]$PrimarySnapshotDir = "",
    [string]$SecondaryTarget = "",
    [int]$RetentionCount = 3,
    [double]$MinFreeSpaceGB = 5.0,
    [double]$StaleThresholdHours = 48.0,
    [double]$CleanOrphanHours = 2.0,
    [switch]$SkipMutex,
    [switch]$CheckStatusOnly,
    [switch]$PassThru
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
    if (-not (Test-Path $filePath)) { return "" }
    $stream = [System.IO.File]::OpenRead($filePath)
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $hashBytes = $sha256.ComputeHash($stream)
    $stream.Close()
    return ([System.BitConverter]::ToString($hashBytes)).Replace("-", "").ToLowerInvariant()
}

# Global Mutex Management (Global\ATHENA_BACKUP_ENGINE_MUTEX)
$mutex = $null
$mutexAcquired = $false

if (-not $SkipMutex) {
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
                "secondary_target" = $SecondaryTarget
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
}

try {
    Write-Host "=========================================="
    Write-Host " ATHENA SECONDARY REPLICATION ENGINE (ENG-31)"
    Write-Host "=========================================="
    Write-Host "Secondary Target   : $SecondaryTarget"
    Write-Host "Retention Count    : $RetentionCount"
    Write-Host "Min Free Space GB  : $MinFreeSpaceGB"

    # 1. Path Safety & Target Validation
    if ([string]::IsNullOrWhiteSpace($SecondaryTarget)) {
        [Console]::Error.WriteLine("Secondary target path (-SecondaryTarget) must be specified.")
        exit 1
    }

    # Reject relative paths and parent traversal navigation
    if (-not [System.IO.Path]::IsPathRooted($SecondaryTarget) -or $SecondaryTarget.Contains("..")) {
        [Console]::Error.WriteLine("Path safety violation: Secondary target must be an absolute path and cannot contain relative navigation ('..').")
        exit 1
    }

    $normalizedSecondary = [System.IO.Path]::GetFullPath($SecondaryTarget).TrimEnd("\", "/")

    # Reject forbidden self-referential roots: D:\Athena and D:\Athena_Backups
    $forbiddenRoots = @("D:\Athena", "D:\Athena_Backups")
    foreach ($fRoot in $forbiddenRoots) {
        $normF = [System.IO.Path]::GetFullPath($fRoot).TrimEnd("\", "/")
        if ($normalizedSecondary.Equals($normF, [StringComparison]::OrdinalIgnoreCase) -or
            $normalizedSecondary.StartsWith($normF + "\", [StringComparison]::OrdinalIgnoreCase) -or
            $normF.StartsWith($normalizedSecondary + "\", [StringComparison]::OrdinalIgnoreCase)) {
            [Console]::Error.WriteLine("Path safety violation: Secondary target '$SecondaryTarget' cannot match or be nested inside repository root or primary backup root.")
            exit 1
        }
    }

    # Ensure secondary target directory exists / is writable
    if (-not (Test-Path $SecondaryTarget)) {
        try {
            New-Item -ItemType Directory -Path $SecondaryTarget -Force | Out-Null
        } catch {
            Emit-BackupEvent @{
                "event" = "secondary_unavailable"
                "state" = "SECONDARY_UNAVAILABLE"
                "error" = "Cannot access or create secondary target: $_"
                "secondary_target" = $SecondaryTarget
            }
            [Console]::Error.WriteLine("Secondary storage target is unavailable or unwritable: $_")
            exit 1
        }
    }

    # Test directory writability
    $probeFile = Join-Path $SecondaryTarget (".probe_" + [Guid]::NewGuid().ToString("N"))
    try {
        [System.IO.File]::WriteAllText($probeFile, "probe", $utf8NoBom)
        Remove-Item -Force $probeFile -ErrorAction SilentlyContinue
    } catch {
        Emit-BackupEvent @{
            "event" = "secondary_unavailable"
            "state" = "SECONDARY_UNAVAILABLE"
            "error" = "Secondary target directory is not writable: $_"
            "secondary_target" = $SecondaryTarget
        }
        [Console]::Error.WriteLine("Secondary target directory is not writable: $_")
        exit 1
    }

    # 2. Secondary Free Space Safeguard
    if ($MinFreeSpaceGB -gt 0) {
        $minFreeBytes = [int64]($MinFreeSpaceGB * 1GB)
        $secDrive = (Get-Item $SecondaryTarget -ErrorAction SilentlyContinue).PSDrive
        if ($null -eq $secDrive) {
            $driveLetter = [System.IO.Path]::GetPathRoot($SecondaryTarget).Substring(0, 1)
            $secDrive = Get-PSDrive $driveLetter -ErrorAction SilentlyContinue
        }
        if ($null -ne $secDrive -and $secDrive.Free -lt $minFreeBytes) {
            $freeMb = [math]::round($secDrive.Free / 1MB, 2)
            Emit-BackupEvent @{
                "event" = "secondary_unavailable"
                "state" = "SECONDARY_UNAVAILABLE"
                "error" = "DISK_FULL: Insufficient disk space on secondary target drive. Required: $MinFreeSpaceGB GB, Available: $freeMb MB"
                "secondary_target" = $SecondaryTarget
            }
            [Console]::Error.WriteLine("Insufficient disk space on secondary target drive. Required: $MinFreeSpaceGB GB, Available: $freeMb MB")
            exit 1
        }
    }

    # 3. Clean Orphaned Staging Directories (> CleanOrphanHours)
    $secStagingParent = Join-Path $SecondaryTarget ".staging"
    if (Test-Path $secStagingParent) {
        $orphanCutoff = [DateTime]::UtcNow.AddHours(-$CleanOrphanHours)
        $orphans = Get-ChildItem -Path $secStagingParent -Directory -ErrorAction SilentlyContinue | Where-Object {
            $_.LastWriteTimeUtc -lt $orphanCutoff
        }
        foreach ($orphan in $orphans) {
            Write-Host "--> Cleaning orphaned secondary staging: $($orphan.FullName)"
            Remove-Item -Recurse -Force $orphan.FullName -ErrorAction SilentlyContinue
        }
    }

    $secSnapshotsParent = Join-Path $SecondaryTarget "snapshots"
    if (-not (Test-Path $secSnapshotsParent)) {
        New-Item -ItemType Directory -Path $secSnapshotsParent -Force | Out-Null
    }

    # Helper: Check Publication Invariant on a Secondary Snapshot Directory
    function Test-SecondarySnapshotValid ([string]$dirPath) {
        if (-not (Test-Path $dirPath)) { return $false }
        $mPath = Join-Path $dirPath "manifest.json"
        $cPath = Join-Path $dirPath ".replication_complete"
        if (-not (Test-Path $mPath) -or -not (Test-Path $cPath)) { return $false }

        try {
            $mRaw = [System.IO.File]::ReadAllText($mPath, [System.Text.Encoding]::UTF8)
            $mObj = $mRaw | ConvertFrom-Json
            if ($mObj.verification_status -ne "VALIDATED") { return $false }
            if ($null -eq $mObj.archive_inventory) { return $false }

            $cRaw = [System.IO.File]::ReadAllText($cPath, [System.Text.Encoding]::UTF8)
            $cObj = $cRaw | ConvertFrom-Json
            if ([string]::IsNullOrWhiteSpace($cObj.backup_id)) { return $false }

            # Verify manifest SHA256 matches marker
            $actualManifestSha = Get-FileSHA256 $mPath
            if ($actualManifestSha -ne $cObj.manifest_sha256) { return $false }

            # Verify archives exist and are non-empty
            $archDir = Join-Path $dirPath "archives"
            foreach ($prop in $mObj.archive_inventory.psobject.Properties) {
                $aPath = Join-Path $archDir $prop.Name
                if (-not (Test-Path $aPath)) { return $false }
                $item = Get-Item $aPath -ErrorAction SilentlyContinue
                if ($null -eq $item -or $item.Length -le 0) { return $false }
            }
            return $true
        } catch {
            return $false
        }
    }

    # 4. Handle Status-Only Check
    if ($CheckStatusOnly) {
        $validSnaps = Get-ChildItem -Path $secSnapshotsParent -Directory -ErrorAction SilentlyContinue | Where-Object {
            Test-SecondarySnapshotValid $_.FullName
        } | Sort-Object LastWriteTimeUtc -Descending

        if ($validSnaps.Count -eq 0) {
            Emit-BackupEvent @{
                "event" = "secondary_unavailable"
                "state" = "SECONDARY_UNAVAILABLE"
                "message" = "No valid secondary snapshots found."
                "secondary_target" = $SecondaryTarget
            }
            Write-Host "No valid secondary snapshots found in $SecondaryTarget"
            exit 0
        }

        $latestSnap = $validSnaps[0]
        $ageHours = ([DateTime]::UtcNow - $latestSnap.LastWriteTimeUtc).TotalHours
        if ($ageHours -gt $StaleThresholdHours) {
            Emit-BackupEvent @{
                "event" = "secondary_backup_stale"
                "state" = "SECONDARY_STALE"
                "backup_id" = $latestSnap.Name
                "age_hours" = [math]::Round($ageHours, 2)
                "stale_threshold_hours" = $StaleThresholdHours
                "secondary_target" = $SecondaryTarget
            }
            Write-Host "SECONDARY_STALE: Latest snapshot $($latestSnap.Name) is $([math]::Round($ageHours, 2)) hours old (> $StaleThresholdHours h threshold)."
        } else {
            Emit-BackupEvent @{
                "event" = "secondary_backup_current"
                "state" = "SECONDARY_CURRENT"
                "backup_id" = $latestSnap.Name
                "age_hours" = [math]::Round($ageHours, 2)
                "secondary_target" = $SecondaryTarget
            }
            Write-Host "SECONDARY_CURRENT: Latest snapshot $($latestSnap.Name) is verified and current."
        }
        exit 0
    }

    # 5. Validate Primary Snapshot Prerequisite
    if ([string]::IsNullOrWhiteSpace($PrimarySnapshotDir)) {
        [Console]::Error.WriteLine("Primary snapshot directory (-PrimarySnapshotDir) must be specified for replication.")
        exit 1
    }

    if (-not (Test-Path $PrimarySnapshotDir)) {
        [Console]::Error.WriteLine("Primary snapshot directory does not exist: $PrimarySnapshotDir")
        exit 1
    }

    $primaryManifestPath = Join-Path $PrimarySnapshotDir "manifest.json"
    if (-not (Test-Path $primaryManifestPath)) {
        [Console]::Error.WriteLine("Primary snapshot is missing manifest.json at $primaryManifestPath.")
        exit 1
    }

    $primaryManifestRaw = [System.IO.File]::ReadAllText($primaryManifestPath, [System.Text.Encoding]::UTF8)
    $primaryManifest = $primaryManifestRaw | ConvertFrom-Json

    if ($primaryManifest.verification_status -ne "VALIDATED") {
        [Console]::Error.WriteLine("Primary snapshot is not in VALIDATED state (status: $($primaryManifest.verification_status)). Cannot replicate unverified primary snapshot.")
        exit 1
    }

    $backupId = $primaryManifest.backup_id
    if ([string]::IsNullOrWhiteSpace($backupId)) {
        $backupId = (Get-Item $PrimarySnapshotDir).Name
    }

    Write-Host "Replicating Backup ID: $backupId"

    # 6. Idempotency Verification
    $destSnapshotDir = Join-Path $secSnapshotsParent $backupId
    if (Test-Path $destSnapshotDir) {
        Write-Host "--> Checking existing secondary snapshot for idempotency..."
        if (Test-SecondarySnapshotValid $destSnapshotDir) {
            # Check direct archive SHA256 against primary manifest
            $destArchDir = Join-Path $destSnapshotDir "archives"
            $allMatch = $true
            foreach ($prop in $primaryManifest.archive_inventory.psobject.Properties) {
                $aPath = Join-Path $destArchDir $prop.Name
                $aHash = Get-FileSHA256 $aPath
                if ($aHash -ne $prop.Value.sha256) {
                    $allMatch = $false
                    break
                }
            }

            if ($allMatch) {
                Emit-BackupEvent @{
                    "event" = "secondary_backup_current"
                    "state" = "SECONDARY_CURRENT"
                    "backup_id" = $backupId
                    "message" = "Snapshot $backupId is already replicated, verified, and current on secondary storage."
                    "secondary_target" = $SecondaryTarget
                }
                Write-Host "--> Snapshot $backupId already exists and is fully verified on secondary storage. Skipping transfer."
                exit 0
            }
        }
        Write-Host "--> Existing secondary snapshot $backupId is incomplete or invalid. Proceeding with fresh staging."
    }

    # 7. Staging and Transfer Phase
    $startTime = [DateTime]::UtcNow
    Emit-BackupEvent @{
        "event" = "secondary_replication_started"
        "state" = "SECONDARY_REPLICATION_IN_PROGRESS"
        "backup_id" = $backupId
        "primary_path" = $PrimarySnapshotDir
        "secondary_target" = $SecondaryTarget
    }

    $stagingRoot = Join-Path $SecondaryTarget ".staging"
    if (-not (Test-Path $stagingRoot)) { New-Item -ItemType Directory -Path $stagingRoot -Force | Out-Null }

    $secStagingDir = Join-Path $stagingRoot $backupId
    if (Test-Path $secStagingDir) { Remove-Item -Recurse -Force $secStagingDir }
    New-Item -ItemType Directory -Path $secStagingDir -Force | Out-Null

    $secStagingArchives = Join-Path $secStagingDir "archives"
    New-Item -ItemType Directory -Path $secStagingArchives -Force | Out-Null

    $totalBytesTransferred = 0

    try {
        # Copy Manifest
        $destManifestPath = Join-Path $secStagingDir "manifest.json"
        Copy-Item -Path $primaryManifestPath -Destination $destManifestPath -Force
        $totalBytesTransferred += (Get-Item $destManifestPath).Length

        # Copy Archives
        $primaryArchDir = Join-Path $PrimarySnapshotDir "archives"
        if (-not (Test-Path $primaryArchDir)) {
            [Console]::Error.WriteLine("Primary archives directory missing at $primaryArchDir")
            exit 1
        }

        foreach ($prop in $primaryManifest.archive_inventory.psobject.Properties) {
            $archName = $prop.Name
            $srcArchPath = Join-Path $primaryArchDir $archName
            if (-not (Test-Path $srcArchPath)) {
                [Console]::Error.WriteLine("Primary archive $archName missing at $srcArchPath")
                exit 1
            }
            $destArchPath = Join-Path $secStagingArchives $archName
            Write-Host "--> Copying archive $archName to secondary staging..."
            Copy-Item -Path $srcArchPath -Destination $destArchPath -Force
            $totalBytesTransferred += (Get-Item $destArchPath).Length
        }
    } catch {
        Emit-BackupEvent @{
            "event" = "secondary_replication_failed"
            "state" = "SECONDARY_REPLICATION_FAILED"
            "backup_id" = $backupId
            "error" = "Transfer failed during secondary staging: $_"
            "secondary_target" = $SecondaryTarget
        }
        if (Test-Path $secStagingDir) { Remove-Item -Recurse -Force $secStagingDir -ErrorAction SilentlyContinue }
        [Console]::Error.WriteLine("Secondary replication transfer failed: $_")
        exit 1
    }

    # 8. Full Direct SHA-256 Verification on Secondary Storage
    Write-Host "--> Performing FULL SHA-256 verification directly from secondary storage..."
    Emit-BackupEvent @{
        "event" = "secondary_verifying"
        "state" = "SECONDARY_VERIFYING"
        "backup_id" = $backupId
        "integrity_mode" = "FULL_SHA256"
    }

    $verifiedArchiveCount = 0
    foreach ($prop in $primaryManifest.archive_inventory.psobject.Properties) {
        $archName = $prop.Name
        $expectedHash = $prop.Value.sha256
        $secArchPath = Join-Path $secStagingArchives $archName

        if (-not (Test-Path $secArchPath)) {
            Emit-BackupEvent @{
                "event" = "secondary_verification_failed"
                "state" = "SECONDARY_VERIFICATION_FAILED"
                "backup_id" = $backupId
                "archive" = $archName
                "error" = "Archive missing after transfer: $secArchPath"
            }
            Remove-Item -Recurse -Force $secStagingDir -ErrorAction SilentlyContinue
            [Console]::Error.WriteLine("Secondary verification failed: Archive $archName missing after transfer.")
            exit 1
        }

        $actualHash = Get-FileSHA256 $secArchPath
        if ($actualHash -ne $expectedHash) {
            Emit-BackupEvent @{
                "event" = "secondary_verification_failed"
                "state" = "SECONDARY_VERIFICATION_FAILED"
                "backup_id" = $backupId
                "archive" = $archName
                "expected_sha256" = $expectedHash
                "actual_sha256" = $actualHash
                "error" = "SHA256 mismatch on secondary media for $archName"
            }
            Remove-Item -Recurse -Force $secStagingDir -ErrorAction SilentlyContinue
            [Console]::Error.WriteLine("CRITICAL CORRUPTION: SHA256 mismatch for $archName on secondary storage! Expected: $expectedHash, Actual: $actualHash")
            exit 1
        }

        Write-Host "  [OK] Secondary archive $archName SHA-256 verified."
        $verifiedArchiveCount++
    }

    # 9. Atomic Promotion to snapshots/<backup_id>
    Write-Host "--> Atomically promoting verified secondary staging to snapshots..."
    if (Test-Path $destSnapshotDir) {
        Remove-Item -Recurse -Force $destSnapshotDir
    }
    Move-Item -Path $secStagingDir -Destination $destSnapshotDir -Force

    # 10. Write Completion Marker (.replication_complete)
    $secManifestPath = Join-Path $destSnapshotDir "manifest.json"
    $secManifestSha256 = Get-FileSHA256 $secManifestPath

    $markerData = @{
        "backup_id" = $backupId
        "manifest_sha256" = $secManifestSha256
        "replication_timestamp_utc" = [DateTime]::UtcNow.ToString("o")
        "replication_agent" = "athena-replication-engine/2.0.0"
        "integrity_mode" = "FULL_SHA256"
        "archives_verified" = $verifiedArchiveCount
        "status" = "VALIDATED"
    }
    $markerJson = $markerData | ConvertTo-Json -Depth 5
    $markerFile = Join-Path $destSnapshotDir ".replication_complete"
    [System.IO.File]::WriteAllText($markerFile, $markerJson, $utf8NoBom)

    Emit-BackupEvent @{
        "event" = "secondary_backup_verified"
        "state" = "SECONDARY_VERIFIED"
        "backup_id" = $backupId
        "archives_verified" = $verifiedArchiveCount
        "secondary_snapshot_path" = $destSnapshotDir
    }

    # 11. Bounded Retention Pruning
    Write-Host "--> Enforcing secondary retention policy (Quota: $RetentionCount)..."
    if ($RetentionCount -lt 1) {
        [Console]::Error.WriteLine("Invalid retention quota: RetentionCount must be >= 1.")
        exit 1
    }

    $allValidSecondary = Get-ChildItem -Path $secSnapshotsParent -Directory -ErrorAction SilentlyContinue | Where-Object {
        Test-SecondarySnapshotValid $_.FullName
    } | Sort-Object LastWriteTimeUtc -Descending

    if ($allValidSecondary.Count -gt $RetentionCount) {
        $toPrune = $allValidSecondary | Select-Object -Skip $RetentionCount
        foreach ($snap in $toPrune) {
            # Safeguard 1: Never delete if remaining valid snapshot count <= 1
            $currentValid = (Get-ChildItem -Path $secSnapshotsParent -Directory -ErrorAction SilentlyContinue | Where-Object {
                Test-SecondarySnapshotValid $_.FullName
            }).Count
            if ($currentValid -le 1) {
                Write-Host "--> Retention guard: Preserving last valid secondary snapshot $($snap.Name)"
                break
            }

            # Safeguard 2: Never prune newest snapshot ($allValidSecondary[0])
            if ($snap.FullName -eq $allValidSecondary[0].FullName) {
                Write-Host "--> Retention guard: Preserving newest snapshot $($snap.Name)"
                continue
            }

            Write-Host "--> Pruning old secondary snapshot: $($snap.Name)"
            Remove-Item -Recurse -Force $snap.FullName -ErrorAction SilentlyContinue
        }
    }

    # 12. Final Metrics & State Transition
    $endTime = [DateTime]::UtcNow
    $durationSeconds = [math]::Round(($endTime - $startTime).TotalSeconds, 3)
    $transferMb = [math]::Round($totalBytesTransferred / 1MB, 2)
    $throughputMbS = if ($durationSeconds -gt 0) { [math]::Round($transferMb / $durationSeconds, 2) } else { 0 }

    Emit-BackupEvent @{
        "event" = "secondary_backup_current"
        "state" = "SECONDARY_CURRENT"
        "backup_id" = $backupId
        "secondary_snapshot_path" = $destSnapshotDir
        "bytes_transferred" = $totalBytesTransferred
        "duration_seconds" = $durationSeconds
        "transfer_rate_mb_s" = $throughputMbS
        "archives_verified" = $verifiedArchiveCount
    }

    Write-Host "=========================================="
    Write-Host " SECONDARY REPLICATION COMPLETED SUCCESSFULLY"
    Write-Host " Backup ID         : $backupId"
    Write-Host " Snapshot Path     : $destSnapshotDir"
    Write-Host " Bytes Transferred : $totalBytesTransferred ($transferMb MB)"
    Write-Host " Duration Seconds  : $durationSeconds s"
    Write-Host " State             : SECONDARY_CURRENT"
    Write-Host "=========================================="

    if ($PassThru) {
        [PSCustomObject]@{
            BackupId = $backupId
            SecondarySnapshotPath = $destSnapshotDir
            BytesTransferred = $totalBytesTransferred
            DurationSeconds = $durationSeconds
            State = "SECONDARY_CURRENT"
            VerifiedArchives = $verifiedArchiveCount
        }
    }

    exit 0
} finally {
    if ($mutexAcquired -and $null -ne $mutex) {
        try {
            $mutex.ReleaseMutex()
        } catch {}
        $mutex.Dispose()
    }
}
