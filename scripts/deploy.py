"""Cross-platform deployment script for Android AI Automation.

Auto-detects OS and installs the appropriate service mechanism:
- Windows: Scheduled Tasks (via Register-ScheduledTask)
- macOS: launchd plist

Usage:
  python scripts/deploy.py install
  python scripts/deploy.py uninstall
  python scripts/deploy.py status
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
DOWNLOAD_API_DIR = PROJECT_ROOT / "Douyin_TikTok_Download_API"


def find_python() -> str:
    candidates = [
        str(BACKEND_DIR / ".venv" / ("Scripts" if os.name == "nt" else "bin") / "python" + (".exe" if os.name == "nt" else "")),
        str(PROJECT_ROOT / ".venv" / ("Scripts" if os.name == "nt" else "bin") / "python" + (".exe" if os.name == "nt" else "")),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    system_python = shutil.which("python") or shutil.which("python3") or sys.executable
    return system_python


def install_windows():
    python_exe = find_python()
    print(f"Python: {python_exe}")
    print(f"Project: {PROJECT_ROOT}")
    print("Platform: Windows - installing Scheduled Tasks")

    ps_script = PROJECT_ROOT / "scripts" / "install_tasks.ps1"
    if ps_script.exists():
        result = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)], capture_output=True, text=True)
        print(result.stdout)
        if result.returncode != 0:
            print(result.stderr)
            sys.exit(result.returncode)
    else:
        print(f"ERROR: {ps_script} not found")
        sys.exit(1)

    print("\nDeployment complete. Tasks will start on next system boot.")
    print('Run "scripts\\check_tasks.ps1" to verify status.')


def install_macos():
    python_exe = find_python()
    print(f"Python: {python_exe}")
    print(f"Project: {PROJECT_ROOT}")
    print("Platform: macOS - installing launchd plists")

    plist_dir = Path.home() / "Library" / "LaunchAgents"
    plist_dir.mkdir(parents=True, exist_ok=True)

    # Task 1: Download API
    plist1 = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.android-ai-automation.download-api</string>
    <key>ProgramArguments</key>
    <array>
        <string>{python_exe}</string>
        <string>start.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{DOWNLOAD_API_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{PROJECT_ROOT}/logs/download-api.out.log</string>
    <key>StandardErrorPath</key>
    <string>{PROJECT_ROOT}/logs/download-api.err.log</string>
</dict>
</plist>'''

    plist1_path = plist_dir / "com.android-ai-automation.download-api.plist"
    plist1_path.write_text(plist1)
    print(f"[OK] Created {plist1_path}")

    # Task 2: Backend
    plist2 = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.android-ai-automation.backend</string>
    <key>ProgramArguments</key>
    <array>
        <string>{python_exe}</string>
        <string>-m</string>
        <string>uvicorn</string>
        <string>app.main:app</string>
        <string>--host</string>
        <string>0.0.0.0</string>
        <string>--port</string>
        <string>8000</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{BACKEND_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{PROJECT_ROOT}/logs/backend.out.log</string>
    <key>StandardErrorPath</key>
    <string>{PROJECT_ROOT}/logs/backend.err.log</string>
</dict>
</plist>'''

    plist2_path = plist_dir / "com.android-ai-automation.backend.plist"
    plist2_path.write_text(plist2)
    print(f"[OK] Created {plist2_path}")

    subprocess.run(["launchctl", "load", str(plist1_path)], check=False)
    subprocess.run(["launchctl", "load", str(plist2_path)], check=False)

    print("\nDeployment complete. Both services loaded and will start on login.")
    print(f"Logs: {PROJECT_ROOT}/logs/")


def uninstall():
    system = platform.system()
    if system == "Windows":
        ps_script = PROJECT_ROOT / "scripts" / "uninstall_tasks.ps1"
        if ps_script.exists():
            subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)])
    elif system == "Darwin":
        plist_dir = Path.home() / "Library" / "LaunchAgents"
        for name in ["com.android-ai-automation.download-api", "com.android-ai-automation.backend"]:
            plist_path = plist_dir / f"{name}.plist"
            if plist_path.exists():
                subprocess.run(["launchctl", "unload", str(plist_path)], check=False)
                plist_path.unlink()
                print(f"[OK] Removed {plist_path}")
    else:
        print(f"Unsupported OS: {system}")
        sys.exit(1)
    print("Uninstall complete.")


def status():
    system = platform.system()
    if system == "Windows":
        ps_script = PROJECT_ROOT / "scripts" / "check_tasks.ps1"
        if ps_script.exists():
            subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)])
    elif system == "Darwin":
        for name in ["com.android-ai-automation.download-api", "com.android-ai-automation.backend"]:
            result = subprocess.run(["launchctl", "list", name], capture_output=True, text=True)
            print(f"=== {name} ===")
            print(result.stdout or "Not loaded")
    else:
        print(f"Unsupported OS: {system}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Deploy Android AI Automation services")
    parser.add_argument("action", choices=["install", "uninstall", "status"], help="Action to perform")
    args = parser.parse_args()

    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    system = platform.system()
    print(f"OS: {system}")

    if args.action == "install":
        if system == "Windows":
            install_windows()
        elif system == "Darwin":
            install_macos()
        else:
            print(f"Unsupported OS: {system}. Only Windows and macOS are supported.")
            print("For Linux: use systemd or supervisor and adapt the launchd plist pattern.")
            sys.exit(1)
    elif args.action == "uninstall":
        uninstall()
    elif args.action == "status":
        status()


if __name__ == "__main__":
    main()
