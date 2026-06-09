# Install Android AI Automation as Windows Scheduled Tasks
# Run this script once to register the two background tasks.
# Requires: PowerShell 5.1+ (no admin needed for current-user tasks)

$ErrorActionPreference = "Stop"
$PROJECT_ROOT = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

# Detect venv Python
$venvDirs = @(
    "$PROJECT_ROOT\backend\.venv\Scripts\python.exe",
    "$PROJECT_ROOT\.venv\Scripts\python.exe"
)
$PYTHON = $null
foreach ($candidate in $venvDirs) {
    if (Test-Path $candidate) {
        $PYTHON = $candidate
        break
    }
}
if (-not $PYTHON) {
    $PYTHON = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $PYTHON) {
    Write-Error "Cannot find Python interpreter. Please activate the venv and retry."
    exit 1
}
Write-Host "Python: $PYTHON"
Write-Host "Project: $PROJECT_ROOT"

# Task 1: Douyin Download API
$task1Name = "android-ai-download-api"
$task1Action = New-ScheduledTaskAction `
    -Execute $PYTHON `
    -Argument "start.py" `
    -WorkingDirectory "$PROJECT_ROOT\Douyin_TikTok_Download_API"

$task1Trigger = New-ScheduledTaskTrigger -AtStartup
$task1Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

$task1Principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$task1 = New-ScheduledTask -Action $task1Action -Trigger $task1Trigger -Settings $task1Settings -Principal $task1Principal -Description "Android AI Automation - Douyin TikTok Download API (port 8080)"

Register-ScheduledTask -TaskName $task1Name -InputObject $task1 -Force
Write-Host "[OK] Registered task: $task1Name"

# Task 2: Backend
$task2Name = "android-ai-backend"
$task2Action = New-ScheduledTaskAction `
    -Execute $PYTHON `
    -Argument "-m uvicorn app.main:app --host 0.0.0.0 --port 8000" `
    -WorkingDirectory "$PROJECT_ROOT\backend"

$task2Trigger = New-ScheduledTaskTrigger -AtStartup
$task2Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

$task2Principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$task2 = New-ScheduledTask -Action $task2Action -Trigger $task2Trigger -Settings $task2Settings -Principal $task2Principal -Description "Android AI Automation - Backend API server (port 8000)"

Register-ScheduledTask -TaskName $task2Name -InputObject $task2 -Force
Write-Host "[OK] Registered task: $task2Name"

Write-Host ""
Write-Host "Installation complete. Both tasks will start on next system boot."
Write-Host "To start them now, run:"
Write-Host "  Start-ScheduledTask -TaskName '$task1Name'"
Write-Host "  Start-ScheduledTask -TaskName '$task2Name'"
Write-Host "Or open taskschd.msc to manage them visually."
