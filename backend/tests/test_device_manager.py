import pytest
from pathlib import Path

import app.core.device_manager as device_manager_module
from app.core.device_manager import Device, DeviceManager


@pytest.mark.asyncio
async def test_take_screenshot_creates_output_parent_directory(tmp_path, monkeypatch):
    async def fake_adb_screenshot(serial, output_path, adb_path):
        Path(output_path).write_bytes(b"fake-png")
        return True

    monkeypatch.setattr(device_manager_module, "adb_screenshot", fake_adb_screenshot)

    manager = DeviceManager(adb_path="adb")
    output_path = tmp_path / "nested" / "screen.png"
    data = await manager.take_screenshot(
        Device(device_id="phone-1", name="Phone", adb_serial="phone-1"),
        str(output_path),
    )

    assert data == b"fake-png"
    assert output_path.exists()
