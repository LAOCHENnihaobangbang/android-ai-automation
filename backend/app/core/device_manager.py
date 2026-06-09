"""DeviceManager - handles ADB device lifecycle and emulator management."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from app.utils.adb_utils import run_adb, list_adb_devices, adb_screenshot
from app.config import settings

logger = logging.getLogger(__name__)

SCREENSHOT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def enforce_screenshot_retention(directory: str | Path, max_files: int = 50) -> None:
    """Keep only the newest screenshot image files in a directory."""
    if max_files < 1:
        return

    path = Path(directory)
    if not path.exists():
        return

    images = [
        p for p in path.iterdir()
        if p.is_file() and p.suffix.lower() in SCREENSHOT_EXTENSIONS
    ]
    overflow = len(images) - max_files
    if overflow <= 0:
        return

    images.sort(key=lambda p: (p.stat().st_mtime, p.name))
    for image in images[:overflow]:
        try:
            image.unlink()
        except OSError as exc:
            logger.warning("Could not delete old screenshot %s: %s", image, exc)


class DeviceStatus(str, Enum):
    OFFLINE = "offline"
    ONLINE = "online"
    BUSY = "busy"
    ERROR = "error"


@dataclass
class Device:
    device_id: str
    name: str
    device_type: str = "emulator"
    adb_serial: str = ""
    status: DeviceStatus = DeviceStatus.OFFLINE
    adb_host: str | None = None
    avd_name: str | None = None

    def __post_init__(self):
        if not self.adb_serial:
            self.adb_serial = self.device_id


class DeviceManager:
    """Manages ADB connections and device pool."""

    def __init__(self, adb_path: str | None = None):
        self.adb_path = adb_path or settings.adb_path
        self._devices: dict[str, Device] = {}

    # ── Device registry ──
    def register(self, device: Device) -> None:
        self._devices[device.device_id] = device

    def unregister(self, device_id: str) -> None:
        self._devices.pop(device_id, None)

    def get(self, device_id: str) -> Device | None:
        return self._devices.get(device_id)

    def list_all(self) -> list[Device]:
        return list(self._devices.values())

    # ── Connectivity ──
    async def connect(self, device_id: str) -> bool:
        device = self._devices.get(device_id)
        if not device:
            logger.warning("Device %s not registered", device_id)
            return False

        if device.adb_host:
            code, stdout, _ = await run_adb("connect", device.adb_host, adb_path=self.adb_path)
            if "connected" not in stdout.lower() and "already" not in stdout.lower():
                return False

        # Verify the device shows up in adb devices
        adb_devices = await list_adb_devices(self.adb_path)
        serials = {d["serial"] for d in adb_devices if d["state"] == "device"}

        if device.adb_serial in serials:
            device.status = DeviceStatus.ONLINE
            logger.info("Device %s connected", device_id)
            return True

        logger.warning("Device %s (serial=%s) not found in adb devices", device_id, device.adb_serial)
        return False

    async def disconnect(self, device_id: str) -> None:
        device = self._devices.get(device_id)
        if device and device.adb_host:
            await run_adb("disconnect", device.adb_host, adb_path=self.adb_path)
        if device:
            device.status = DeviceStatus.OFFLINE

    async def refresh_status(self) -> None:
        """Sync device statuses with actual ADB state."""
        adb_devices = await list_adb_devices(self.adb_path)
        online_serials = {d["serial"] for d in adb_devices if d["state"] == "device"}

        for device in self._devices.values():
            if device.status == DeviceStatus.BUSY:
                continue
            old = device.status
            device.status = DeviceStatus.ONLINE if device.adb_serial in online_serials else DeviceStatus.OFFLINE
            if old != device.status:
                logger.info("Device %s: %s → %s", device.device_id, old.value, device.status.value)

    # ── Device acquisition ──
    async def acquire_device(self) -> Device | None:
        """Find an available ONLINE device and mark it BUSY."""
        await self.refresh_status()
        for device in self._devices.values():
            if device.status == DeviceStatus.ONLINE:
                device.status = DeviceStatus.BUSY
                return device
        return None

    async def release_device(self, device_id: str) -> None:
        device = self._devices.get(device_id)
        if device and device.status == DeviceStatus.BUSY:
            device.status = DeviceStatus.ONLINE
            logger.info("Device %s released", device_id)

    # ── Screenshot ──
    async def take_screenshot(self, device: Device, output_path: str) -> bytes | None:
        """Take a screenshot and return bytes."""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        ok = await adb_screenshot(device.adb_serial, output_path, adb_path=self.adb_path)
        if not ok:
            return None
        enforce_screenshot_retention(Path(output_path).parent, settings.max_screenshots_per_dir)
        with open(output_path, "rb") as f:
            return f.read()

    # ── Emulator helpers ──
    async def start_emulator(self, avd_name: str) -> bool:
        """Launch an Android emulator AVD."""
        proc = await asyncio.create_subprocess_exec(
            "emulator", "-avd", avd_name, "-no-window", "-no-audio",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        # Emulator takes time to boot; caller should poll adb
        logger.info("Emulator %s launching (PID %d)...", avd_name, proc.pid)
        return True

    async def stop_emulator(self, device_id: str) -> None:
        device = self._devices.get(device_id)
        if device:
            await run_adb("-s", device.adb_serial, "emu", "kill", adb_path=self.adb_path)
