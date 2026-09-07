# ATHENA Workspace Server Graceful Shutdown Script (Windows Native)

$ErrorActionPreference = "Continue"

Write-Host "Stopping ATHENA Workspace Server on port 8000..." -ForegroundColor Yellow

# Find processes listening on port 8000
$Connections = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue

if ($Connections) {
    $Pids = $Connections | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($ProcessId in $Pids) {
        $Proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
        if ($Proc) {
            Write-Host "Sending stop signal to process $($Proc.ProcessName) (PID: $ProcessId)..." -ForegroundColor Cyan
            Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "ATHENA Workspace Server stopped." -ForegroundColor Green
} else {
    Write-Host "No active ATHENA server process found listening on port 8000." -ForegroundColor Gray
}
