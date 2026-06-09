"""
Smoke test for a real Android device: ADB connection, screenshot, UI dump,
UI parsing, and optional back-button action.

Run:
  python test_pipeline.py
  python test_pipeline.py --device <adb-serial>
  python test_pipeline.py --device <adb-serial> --press-back
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.core.action_executor import ActionExecutor
from app.core.ai_agent import AIAction
from app.core.device_manager import Device, DeviceManager
from app.core.ui_parser import UIParser
from app.utils.adb_utils import list_adb_devices
from app.utils.image_utils import encode_screenshot


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Android AI Automation real-device smoke test")
    parser.add_argument("--device", help="ADB serial, for example R58Nxxxx or emulator-5554")
    parser.add_argument("--name", default="Android Device", help="Friendly device name")
    parser.add_argument("--adb-path", default=settings.adb_path, help="Path to adb executable")
    parser.add_argument(
        "--output-dir",
        default=str(Path(settings.data_dir) / "screenshots"),
        help="Directory for smoke-test screenshots",
    )
    parser.add_argument(
        "--press-back",
        action="store_true",
        help="Also execute one Back action to prove control works",
    )
    return parser.parse_args()


async def choose_device(adb_path: str, requested_serial: str | None) -> str | None:
    adb_devices = await list_adb_devices(adb_path)
    online = [d for d in adb_devices if d["state"] == "device"]

    if requested_serial:
        for device in online:
            if device["serial"] == requested_serial:
                return requested_serial
        print(f"FAILED: {requested_serial} is not listed as an authorized ADB device.")
        print("Run `adb devices -l` and confirm the state is `device`, not `unauthorized` or `offline`.")
        return None

    if not online:
        print("FAILED: No authorized ADB devices found.")
        print("Connect a phone, enable USB debugging, accept the RSA prompt, then run `adb devices -l`.")
        return None

    if len(online) > 1:
        print("Multiple devices found; using the first one. Pass --device to choose explicitly.")
    return online[0]["serial"]


async def main() -> None:
    args = parse_args()
    serial = await choose_device(args.adb_path, args.device)
    if not serial:
        return

    print("=" * 60)
    print("Android AI Automation - Real Device Smoke Test")
    print("=" * 60)
    print(f"ADB:    {args.adb_path}")
    print(f"Device: {serial}")

    dm = DeviceManager(adb_path=args.adb_path)
    device = Device(
        device_id=serial,
        name=args.name,
        device_type="physical",
        adb_serial=serial,
    )
    dm.register(device)

    print("\n[1] Connecting...")
    connected = await dm.connect(serial)
    print(f"    Connected: {connected}, Status: {device.status}")
    if not connected:
        print("FAILED: Could not connect to device")
        return

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    screenshot_path = output_dir / f"smoke_{serial.replace(':', '_')}.png"

    print("\n[2] Taking screenshot...")
    screenshot_bytes = await dm.take_screenshot(device, str(screenshot_path))
    if not screenshot_bytes:
        print("    FAILED")
        return
    b64 = encode_screenshot(screenshot_bytes)
    print(f"    Screenshot: {screenshot_path}")
    print(f"    Bytes: {len(screenshot_bytes)}, base64 chars: {len(b64)}")

    print("\n[3] Dumping UI hierarchy...")
    executor = ActionExecutor(dm)
    xml_str = await executor.get_ui_hierarchy(device)
    print(f"    Raw XML length: {len(xml_str)} chars")

    print("\n[4] Parsing UI tree...")
    parser = UIParser(max_elements=200)
    ui_tree = parser.parse_xml(xml_str)
    flat_all = parser.flatten(ui_tree)
    prompt_text = parser.to_prompt_context(ui_tree)
    print(f"    All elements: {len(flat_all)}")
    print(f"    Prompt context chars: {len(prompt_text)}")

    print("\n[5] Prompt Context Preview:")
    print("    " + "-" * 50)
    for line in prompt_text.splitlines()[:40]:
        print(f"    {line}")

    if args.press_back:
        print("\n[6] Pressing Back...")
        ok = await executor.execute(device, AIAction(action_type="press_back", params={}))
        print(f"    Back action: {ok}")

    print("\n" + "=" * 60)
    print("Smoke test completed")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
