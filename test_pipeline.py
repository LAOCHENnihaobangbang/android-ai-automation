"""
End-to-end pipeline test: screenshot + UI dump + parse + AI prompt preview.
Run with: python test_pipeline.py
"""

import asyncio
import sys
sys.path.insert(0, "D:/美团团购/android-ai-automation/backend")

from app.core.device_manager import DeviceManager, Device, DeviceStatus
from app.core.action_executor import ActionExecutor
from app.core.ui_parser import UIParser
from app.utils.image_utils import encode_screenshot
from app.config import settings


async def main():
    print("=" * 60)
    print("Android AI Automation - Pipeline Test")
    print("=" * 60)

    # 1. Setup device
    dm = DeviceManager(adb_path="D:/Android/Sdk/platform-tools/adb.exe")
    device = Device(
        device_id="emulator-5554",
        name="Pixel 6 Emulator",
        adb_serial="emulator-5554",
    )
    dm.register(device)

    # 2. Connect
    print("\n[1] Connecting to emulator-5554...")
    connected = await dm.connect("emulator-5554")
    print(f"    Connected: {connected}, Status: {device.status}")

    if not connected:
        print("FAILED: Could not connect to emulator")
        return

    # 3. Screenshot
    print("\n[2] Taking screenshot...")
    screenshot_bytes = await dm.take_screenshot(device, "D:/美团团购/android-ai-automation/data/screenshots/test_pipeline.png")
    if screenshot_bytes:
        print(f"    Screenshot size: {len(screenshot_bytes)} bytes")
        b64 = encode_screenshot(screenshot_bytes)
        print(f"    Base64 encoded length: {len(b64)} chars (for Claude API)")
    else:
        print("    FAILED")
        return

    # 4. UI Hierarchy
    print("\n[3] Dumping UI hierarchy...")
    executor = ActionExecutor(dm)
    xml_str = await executor.get_ui_hierarchy(device)
    print(f"    Raw XML length: {len(xml_str)} chars")

    # 5. Parse + Prune
    print("\n[4] Parsing UI tree...")
    parser = UIParser(max_elements=200)
    ui_tree = parser.parse_xml(xml_str)

    # Flatten all elements (pre-prune)
    flat_all = parser.flatten(ui_tree)
    print(f"    All elements: {len(flat_all)}")

    # Prune and flatten
    pruned = parser.prune(ui_tree)
    flat_pruned = parser.flatten(pruned)
    print(f"    After pruning: {len(flat_pruned)}")

    # 6. AI prompt preview
    print("\n[5] AI Prompt Context (first 80 lines):")
    print("    " + "-" * 50)
    prompt_text = parser.to_prompt_context(ui_tree)
    lines = prompt_text.split("\n")
    for line in lines[:80]:
        print(f"    {line}")
    if len(lines) > 80:
        print(f"    ... ({len(lines)} total lines, ~{len(prompt_text)} chars)")

    # 7. Summary
    print("\n" + "=" * 60)
    print("Pipeline Test PASSED")
    print(f"  Screenshot: OK ({len(screenshot_bytes)} bytes)")
    print(f"  UI Tree:    OK ({len(xml_str)} chars raw → {len(prompt_text)} chars for AI)")
    print(f"  Elements:   {len(flat_all)} all → {len(flat_pruned)} meaningful")
    print(f"  Ready for Claude API integration!")
    print("=" * 60)

    await dm.disconnect("emulator-5554")


if __name__ == "__main__":
    asyncio.run(main())
