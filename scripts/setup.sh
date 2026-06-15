#!/usr/bin/env bash
# Android AI Automation -- one-step setup (macOS)
# Run: ./scripts/setup.sh
# Auto-detects OS, ADB, ffmpeg, and pre-fills platform-specific .env defaults.
set -euo pipefail
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT"

echo ""
echo "========================================"
echo " Android AI Automation -- Setup"
echo " Platform: macOS"
echo " Project:  $PROJECT"
echo "========================================"
echo ""

# [1/6] Python
echo "[1/6] Checking Python..."
if command -v python3 &>/dev/null; then
    PY=python3
elif command -v python &>/dev/null; then
    PY=python
else
    echo "  FAILED: Python not found."
    echo "  Install: brew install python"
    exit 1
fi
echo "  OK : $($PY --version 2>&1)"

# [2/6] Venv + deps
echo "[2/6] Setting up Python virtual environments..."
VENV_DIR="$PROJECT/backend/.venv"
if [ ! -d "$VENV_DIR" ]; then $PY -m venv "$VENV_DIR" && echo "  Created backend venv"; else echo "  Backend venv exists"; fi
PIP="$VENV_DIR/bin/pip"
PYTHON="$VENV_DIR/bin/python"
$PIP install -q -r "$PROJECT/backend/requirements.txt"
echo "  Backend dependencies installed"

DL_VENV="$PROJECT/Douyin_TikTok_Download_API/.venv"
if [ ! -d "$DL_VENV" ]; then $PY -m venv "$DL_VENV" && echo "  Created download API venv"; else echo "  Download API venv exists"; fi
"$DL_VENV/bin/pip" install -q -r "$PROJECT/Douyin_TikTok_Download_API/requirements.txt"
echo "  Download API dependencies installed"

# [3/6] Detect ADB
echo "[3/6] Detecting ADB..."
ADB_FOUND=""
for candidate in "adb" "$HOME/Library/Android/sdk/platform-tools/adb" "/usr/local/bin/adb" "/opt/homebrew/bin/adb"; do
    if [ "$candidate" = "adb" ]; then
        if command -v adb &>/dev/null; then ADB_FOUND="$(command -v adb)"; break; fi
    elif [ -f "$candidate" ]; then
        ADB_FOUND="$candidate"; break
    fi
done
ADB_DEFAULT="adb"
if [ -n "$ADB_FOUND" ]; then
    echo "  OK : $ADB_FOUND"
    if [ "$ADB_FOUND" != "adb" ] && [ "$ADB_FOUND" != "$(command -v adb 2>/dev/null || echo '')" ]; then
        ADB_DEFAULT="$ADB_FOUND"
    fi
else
    echo "  WARN: ADB not found. Install: brew install android-platform-tools"
fi

# [4/6] Detect ffmpeg
echo "[4/6] Detecting ffmpeg..."
if command -v ffmpeg &>/dev/null; then
    echo "  OK : ffmpeg found in PATH ($(command -v ffmpeg))"
elif [ -f "$PROJECT/ffmpeg" ]; then
    echo "  OK : ffmpeg found in project root"
else
    echo "  WARN: ffmpeg not found. Install: brew install ffmpeg"
fi

# [5/6] .env with platform defaults
echo "[5/6] Configuring .env..."
ENV_FILE="$PROJECT/.env"
IS_NEW=false
if [ ! -f "$ENV_FILE" ]; then
    cp "$PROJECT/.env.example" "$ENV_FILE"
    IS_NEW=true
    echo "  Created .env from .env.example"
else
    echo "  .env already exists"
fi

REPORT_DIR="$HOME/douyin-reports"

# Update or append platform-specific settings
tmpfile=$(mktemp)
found_report=0
found_adb=0
found_daemon=0
while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
        REPORT_OUTPUT_DIR=*) echo "REPORT_OUTPUT_DIR=$REPORT_DIR" >> "$tmpfile"; found_report=1 ;;
        CONTENT_TASK_RETENTION=*) echo "CONTENT_TASK_RETENTION=20" >> "$tmpfile"; found_daemon=1 ;;
        RULES_DIR=*) echo "RULES_DIR=data/rules" >> "$tmpfile"; found_daemon=1 ;;
        ADB_PATH=*) 
            if [ "$ADB_DEFAULT" != "adb" ]; then echo "ADB_PATH=$ADB_DEFAULT" >> "$tmpfile"; found_adb=1
            else echo "$line" >> "$tmpfile"; fi ;;
        *) echo "$line" >> "$tmpfile" ;;
    esac
done < "$ENV_FILE"

[ "$found_report" -eq 0 ] && echo "REPORT_OUTPUT_DIR=$REPORT_DIR" >> "$tmpfile"
[ "$found_daemon" -eq 0 ] && printf "CONTENT_TASK_RETENTION=20\nRULES_DIR=data/rules\n" >> "$tmpfile"
[ "$found_adb" -eq 0 ] && [ "$ADB_DEFAULT" != "adb" ] && echo "ADB_PATH=$ADB_DEFAULT" >> "$tmpfile"

mv "$tmpfile" "$ENV_FILE"

if [ "$IS_NEW" = true ]; then
    echo "  Pre-filled platform defaults for macOS:"
    echo "    ADB_PATH          = $ADB_DEFAULT"
    echo "    REPORT_OUTPUT_DIR = $REPORT_DIR"
    echo "  >>> EDIT .env to add your API keys! <<<"
fi

# [6/6] Dirs + DB
echo "[6/6] Creating directories and database..."
mkdir -p data/screenshots data/content_tasks data/rules/processed data/exports logs

if [ ! -f "data/rules/sample_rule.json" ]; then
    printf '{"search_keywords":["中医夏季养生"],"min_likes":10000,"max_videos":10,"content_hints":["中医","养生","健康"]}' > "data/rules/sample_rule.json"
fi

cd "$PROJECT/backend"
$PYTHON -c "import asyncio; from app.database import init_db; asyncio.run(init_db())"
echo "  Directories and database ready"

# Summary
echo ""
echo "========================================"
echo " Setup complete!"
echo "========================================"
echo ""
echo " Platform defaults pre-filled in .env."
echo " >>> Open .env and add your API keys now. <<<"
echo ""
echo " Next steps:"
echo "  1. nano .env"
echo "  2. python3 scripts/deploy.py install"
echo "  3. python3 test_pipeline.py --device <serial>"
echo ""
echo " Full documentation: GETTING_STARTED.md"
echo ""
