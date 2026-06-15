# Android AI Automation -- one-step setup (Windows)
# Run: .\scripts\setup.ps1
# Auto-detects OS, ADB, ffmpeg, and pre-fills platform-specific .env defaults.

$ErrorActionPreference = "Stop"
$PROJECT = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $PROJECT

Write-Host ""
Write-Host "========================================"
Write-Host " Android AI Automation -- Setup"
Write-Host " Platform: Windows"
Write-Host " Project:  $PROJECT"
Write-Host "========================================"
Write-Host ""

# ── [1/6] Python ──
Write-Host "[1/6] Checking Python..."
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    Write-Host "  FAILED: Python not found."
    Write-Host "  Install Python 3.11+ from https://python.org"
    Write-Host "  Make sure 'Add Python to PATH' is checked during install."
    exit 1
}
$ver = & python --version 2>&1
Write-Host "  OK : $ver"

# ── [2/6] Venv + backend deps ──
Write-Host "[2/6] Setting up Python virtual environments..."
$venvDir = "$PROJECT\backend\.venv"
if (-not (Test-Path $venvDir)) { & python -m venv $venvDir; Write-Host "  Created backend venv" } else { Write-Host "  Backend venv exists" }
$pip = "$venvDir\Scripts\pip.exe"
$py  = "$venvDir\Scripts\python.exe"
& $pip install -q -r "$PROJECT\backend\requirements.txt"
Write-Host "  Backend dependencies installed"

$dlVenv = "$PROJECT\Douyin_TikTok_Download_API\.venv"
if (-not (Test-Path $dlVenv)) { & python -m venv $dlVenv; Write-Host "  Created download API venv" } else { Write-Host "  Download API venv exists" }
& "$dlVenv\Scripts\pip.exe" install -q -r "$PROJECT\Douyin_TikTok_Download_API\requirements.txt"
Write-Host "  Download API dependencies installed"

# ── [3/6] Detect ADB ──
Write-Host "[3/6] Detecting ADB..."
$adbFound = $null
$adbCandidates = @(
    "adb",
    "C:\Program Files (x86)\pcsuite\adb\adb.exe",
    "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
    "C:\platform-tools\adb.exe"
)
foreach ($c in $adbCandidates) {
    if ($c -eq "adb") {
        $cmd = Get-Command adb -ErrorAction SilentlyContinue
        if ($cmd) { $adbFound = $cmd.Source; break }
    } elseif (Test-Path $c) {
        $adbFound = $c; break
    }
}
$adbPathDefault = "adb"
if ($adbFound) {
    Write-Host "  OK : $adbFound"
    if ($adbFound -ne "adb.exe" -and $adbFound -ne (Get-Command adb -ErrorAction SilentlyContinue).Source) {
        $adbPathDefault = $adbFound
    }
} else {
    Write-Host "  WARN: ADB not found."
    Write-Host "         Download Android Platform Tools from:"
    Write-Host "         https://developer.android.com/tools/releases/platform-tools"
    Write-Host "         Or install Xiaomi PC Suite if using a Xiaomi phone."
    Write-Host "         Then set ADB_PATH in .env to the adb.exe location."
}

# ── [4/6] Detect ffmpeg ──
Write-Host "[4/6] Detecting ffmpeg..."
$ffFound = $false
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    Write-Host "  OK : ffmpeg found in PATH"
    $ffFound = $true
} elseif (Test-Path "$PROJECT\ffmpeg.exe") {
    Write-Host "  OK : ffmpeg.exe found in project root"
    $ffFound = $true
} elseif (Test-Path "$PROJECT\backend\ffmpeg.exe") {
    Write-Host "  OK : ffmpeg.exe found in backend/"
    $ffFound = $true
} else {
    Write-Host "  WARN: ffmpeg not found."
    Write-Host "         Download from https://ffmpeg.org/"
    Write-Host "         Place ffmpeg.exe and ffprobe.exe in the project root."
    Write-Host "         Without ffmpeg, frame extraction from videos will be skipped."
}

# ── [5/6] Generate .env with platform defaults ──
Write-Host "[5/6] Configuring .env..."
$envFile = "$PROJECT\.env"
$isNew = $false
if (-not (Test-Path $envFile)) {
    Copy-Item "$PROJECT\.env.example" $envFile
    $isNew = $true
    Write-Host "  Created .env from .env.example"
} else {
    Write-Host "  .env already exists"
}

# Auto-fill platform-specific defaults (only if new .env or value is placeholder)
$envContent = Get-Content $envFile -Raw
$lines = $envContent -split "`r`n|`n"

# Determine report output dir
$reportDir = "D:\douyin-reports\"
if (-not (Test-Path "D:\")) {
    $reportDir = "$env:USERPROFILE\douyin-reports\"
    Write-Host "  NOTE: D: drive not found, using $reportDir"
}

$outLines = @()
$foundReportDir = $false
$foundAdbPath = $false
$foundDaemon = $false
foreach ($line in $lines) {
    if ($line -match "^REPORT_OUTPUT_DIR=") { $outLines += "REPORT_OUTPUT_DIR=$reportDir"; $foundReportDir = $true }
    elseif ($line -match "^CONTENT_TASK_RETENTION=") { $outLines += "CONTENT_TASK_RETENTION=20"; $foundDaemon = $true }
    elseif ($line -match "^RULES_DIR=") { $outLines += "RULES_DIR=data/rules"; $foundDaemon = $true }
    elseif ($line -match "^ADB_PATH=" -and $adbPathDefault -ne "adb") { $outLines += "ADB_PATH=$adbPathDefault"; $foundAdbPath = $true }
    else { $outLines += $line }
}

if (-not $foundReportDir) { $outLines += "REPORT_OUTPUT_DIR=$reportDir" }
if (-not $foundDaemon) { $outLines += "CONTENT_TASK_RETENTION=20`nRULES_DIR=data/rules" }
if (-not $foundAdbPath -and $adbPathDefault -ne "adb") { $outLines += "ADB_PATH=$adbPathDefault" }

$outLines -join "`r`n" | Set-Content $envFile -Encoding utf8

if ($isNew) {
    Write-Host "  Pre-filled platform defaults for Windows:"
    Write-Host "    ADB_PATH          = $adbPathDefault"
    Write-Host "    REPORT_OUTPUT_DIR = $reportDir"
    Write-Host "  >>> EDIT .env to add your API keys! <<<"
}

# ── [6/6] Dirs + Database ──
Write-Host "[6/6] Creating directories and database..."
$dirs = @("data", "data\screenshots", "data\content_tasks", "data\rules", "data\rules\processed", "data\exports", "logs")
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

# Create sample rule if none exist
$sampleRulePath = "data\rules\sample_rule.json"
if (-not (Test-Path $sampleRulePath)) {
    $sampleRule = '{"search_keywords":["中医夏季养生"],"min_likes":10000,"max_videos":10,"content_hints":["中医","养生","健康"]}'
    $sampleRule | Set-Content $sampleRulePath -Encoding utf8
}

Set-Location $PROJECT\backend
& $py -c "import asyncio; from app.database import init_db; asyncio.run(init_db())"
Write-Host "  Directories and database ready"

# ── Summary ──
Write-Host ""
Write-Host "========================================"
Write-Host " Setup complete!"
Write-Host "========================================"
Write-Host ""
Write-Host " Platform defaults pre-filled in .env."
Write-Host " >>> Open .env and add your API keys now. <<<"
Write-Host ""
Write-Host " Next steps:"
Write-Host "  1. notepad .env"
Write-Host "  2. python scripts\deploy.py install"
Write-Host "  3. python test_pipeline.py --device <serial>"
Write-Host ""
Write-Host " Full documentation: GETTING_STARTED.md"
Write-Host ""
