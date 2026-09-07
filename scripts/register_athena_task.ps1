# ATHENA Native Windows Scheduled Task Registration Script
# Registers 'ATHENA_Workspace_Server' Scheduled Task on Windows

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AthenaRoot = Resolve-Path "$ScriptDir\.."
$StartScript = "$ScriptDir\start_athena.ps1"
$TaskName = "ATHENA_Workspace_Server"

Write-Host "Registering Native Windows Scheduled Task: '$TaskName'..." -ForegroundColor Cyan

# Define Action
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$StartScript`"" -WorkingDirectory $AthenaRoot

# Define Trigger (At Logon or System Startup)
$Trigger = New-ScheduledTaskTrigger -AtLogOn

# Define Settings (Auto-restart on failure, execution limit disabled for long-running server)
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Hours 0)

# Register Task
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "ATHENA Quantitative Research Workspace Server (Loopback 127.0.0.1:8000)" -Force | Out-Null

Write-Host "Scheduled Task '$TaskName' successfully registered!" -ForegroundColor Green
Write-Host "To start manually: Start-ScheduledTask -TaskName '$TaskName'" -ForegroundColor Gray
Write-Host "To unregister: Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false" -ForegroundColor Gray
