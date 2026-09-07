# ATHENA Workspace Server Startup Script (Windows Native)
# Binds exclusively to 127.0.0.1:8000 using Python 3.12 (.venv312)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AthenaRoot = Resolve-Path "$ScriptDir\.."
$VenvPython = "$AthenaRoot\.venv312\Scripts\python.exe"
$LogDir = "$AthenaRoot\logs"
$LogFile = "$LogDir\athena_server.log"

# Ensure D: drive logs directory exists
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# Verify Python 3.12 virtual environment exists
if (-not (Test-Path $VenvPython)) {
    Write-Error "Python 3.12 virtual environment not found at '$VenvPython'. Run DEPLOY-02.2 setup first."
    exit 1
}

Write-Host "Starting ATHENA Workspace Server on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Write-Host "Working Directory: $AthenaRoot" -ForegroundColor Gray
Write-Host "Log Output: $LogFile" -ForegroundColor Gray

# Set working directory to repository root on D: drive
Set-Location -Path $AthenaRoot

# Execute Uvicorn server bound strictly to loopback interface 127.0.0.1
& $VenvPython -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000 *>> $LogFile
