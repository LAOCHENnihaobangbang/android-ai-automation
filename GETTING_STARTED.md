# Getting Started — Android AI Automation

> **Read this first.** This document covers everything you need to go from a fresh `git clone` to a running automation system on any supported machine.

---

## What This Project Does

- **Pipeline A (UI Automation)**: Controls a physical Android phone over USB-ADB. Opens Douyin, searches for videos matching your rules, copies share links.
- **Pipeline B (Content Understanding)**: Downloads Douyin videos, extracts keyframes, sends them to Doubao for structured analysis, produces a detailed video understanding report.
- **Daemon mode**: Both pipelines run unattended. Rules are JSON files you drop into `data/rules/`. The system picks them up and processes videos automatically.

---

## Prerequisites

| Requirement | Windows | macOS |
|---|---|---|
| Python 3.11+ | [python.org](https://python.org) | `brew install python` |
| Git | [git-scm.com](https://git-scm.com) | `brew install git` |
| ADB (phone control) | [platform-tools](https://developer.android.com/tools/releases/platform-tools) or Xiaomi PC Suite | `brew install android-platform-tools` |
| ffmpeg (frame extraction) | [ffmpeg.org](https://ffmpeg.org/) — place `ffmpeg.exe` in project root, or add to PATH | `brew install ffmpeg` |
| Douyin app on phone | Play Store / APK | — |

Phone requirements:
- USB debugging enabled (Developer Options)
- USB connected, RSA authorization accepted (`adb devices -l` shows `device`)
- Douyin app installed and logged in

---

## Quick Start (All Platforms)

### Step 1 — Clone and Setup

```bash
git clone <repo-url> android-ai-automation
cd android-ai-automation
```

Then run the one-step setup:

**Windows:**
```powershell
.\scripts\setup.ps1
```

**macOS:**
```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

The setup script will:
1. Check Python 3.11+
2. Create virtual environments
3. Install all dependencies
4. Generate `.env` from `.env.example` with platform-specific defaults
5. Create required directories (`data/`, `logs/`)
6. Initialize the SQLite database
7. Report ADB and ffmpeg status

### Step 2 — Configure

Edit `.env` in the project root. The setup script pre-filled platform-specific defaults, but you must fill in:

```ini
# REQUIRED — Your Ark/Volcengine API key (doubao models)
AI_API_KEY=ark-your-key-here
AI_MODEL=doubao-seed-2-0-pro

UNDERSTANDING_AI_API_KEY=ark-your-key-here
UNDERSTANDING_AI_MODEL=doubao-seed-2-0-lite-260428

# Optional — Set your ADB path if not auto-detected
ADB_PATH=adb

# Optional — D: drive on Windows, home dir on macOS
REPORT_OUTPUT_DIR=D:\douyin-reports```

If your phone uses a non-standard ADB path, update `ADB_PATH` accordingly. The setup script will have reported what it found.

### Step 3 — Deploy as Background Service

```bash
python scripts/deploy.py install
```

This registers the two processes (download API on port 8080, backend on port 8000) with the OS service manager:
- **Windows**: Scheduled Tasks (startup trigger, auto-restart on crash)
- **macOS**: launchd plists in `~/Library/LaunchAgents/`

Verify deployment:
```bash
python scripts/deploy.py status
```

---

## Platform-Specific Notes

### Windows

- ADB is often at `C:\Program Files (x86)\pcsuitedbdb.exe` (Xiaomi) or `%LOCALAPPDATA%\Android\Sdk\platform-toolsdb.exe` (Android SDK)
- ffmpeg: the project looks for `ffmpeg.exe` in the project root first, then falls back to PATH
- Report output defaults to `D:\douyin-reports\` — change if you don't have a D: drive

### macOS

- ADB: typically at `~/Library/Android/sdk/platform-tools/adb` after installing platform-tools
- ffmpeg: must be installed via `brew install ffmpeg` (the project uses `shutil.which("ffmpeg")` on macOS)
- Report output defaults to `~/douyin-reports/`
- After cloning, make scripts executable: `chmod +x scripts/*.sh`

### Moving Between Machines

1. Copy the entire project folder (or re-clone from GitHub)
2. Run the setup script for your new OS
3. Copy your API keys into `.env`
4. Update `ADB_PATH` if the new machine has ADB at a different location
5. Update `REPORT_OUTPUT_DIR` to a path that exists on the new machine
6. Run `python scripts/deploy.py install`
7. On the old machine: `python scripts/deploy.py uninstall`

---

## Using the Automation

### Trigger a Douyin Browsing Session

Drop a JSON rule file into `data/rules/`:

```json
{
  "search_keywords": ["中医夏季养生"],
  "min_likes": 10000,
  "max_videos": 10,
  "content_hints": ["中医", "养生", "健康"]
}
```

The scheduler picks it up within 30 seconds, runs a browsing session on the phone, and feeds discovered links into the content understanding pipeline.

Reports appear in your `REPORT_OUTPUT_DIR` as `task_N_report.md`.

### Manual Content Analysis

Open the frontend at `http://localhost:8000`, go to Content Tasks, paste a Douyin share link, and click Create + Start.

### Check Status

```bash
python scripts/deploy.py status
```

- Backend health: `http://localhost:8000/api/health`
- Download API: `http://localhost:8080/docs`

---

## Directory Layout

```
android-ai-automation/
  backend/               FastAPI backend (port 8000)
    app/core/             Automation engine, scheduler, pipeline
    app/api/              REST endpoints
    tests/                Pytest test suite
  frontend/              React dashboard (port 5173 dev)
  Douyin_TikTok_Download_API/   Video download service (port 8080)
  scripts/               Setup, deploy, and management scripts
  data/
    rules/                Drop JSON rule files here
    rules/processed/      Completed rule files
    content_tasks/        Task artifacts (auto-cleaned, 20 retained)
    screenshots/          UI automation screenshots (50 max)
  logs/                  Runtime logs
  .env                   Your configuration (gitignored)
  .env.example           Configuration template
```

---

## Troubleshooting

| Problem | Check |
|---|---|
| ADB not found | Run `adb devices -l`. If no devices: enable USB debugging, accept RSA prompt on phone, replug cable. Set `ADB_PATH` in `.env` if ADB is at a non-standard location. |
| ffmpeg not found | Windows: download from ffmpeg.org, place `ffmpeg.exe` in project root. macOS: `brew install ffmpeg`. |
| Phone not detected | `adb devices -l` must show `device` (not `unauthorized` or `offline`). Try a different USB cable or port. |
| `python` not found | Install Python 3.11+ and ensure "Add to PATH" is checked (Windows). On macOS, use `python3`. |
| Permission denied (macOS) | Run `chmod +x scripts/setup.sh scripts/*.ps1` |
| Service won't start | Run `python scripts/deploy.py status` for diagnostics. Check `logs/` for error output. |
| API key errors | Verify your Ark/Volcengine API key is active and has doubao model access. |
| Download API returns errors | The Douyin download API has its own `config.yaml` with cookie settings. Verify it's on port 8080 and reachable. |
