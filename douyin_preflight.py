from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import uiautomator2 as u2

from app.config import settings
from app.core.douyin_preflight import run_douyin_preflight


async def main() -> int:
    parser = argparse.ArgumentParser(description="Run a Douyin preflight check on a connected Android phone.")
    parser.add_argument("--device", required=True, help="ADB serial of the phone")
    parser.add_argument("--adb-path", default=settings.adb_path, help="Path to adb executable")
    args = parser.parse_args()

    device = u2.connect(args.device)
    current = device.app_current()
    report = await run_douyin_preflight(
        requested_serial=args.device,
        current_package=current.get("package"),
        current_activity=current.get("activity"),
        adb_path=args.adb_path,
    )

    print(json.dumps(report.__dict__, ensure_ascii=False, indent=2))
    return 0 if report.ready else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
