"""ActionExecutor - translates AI decisions into uiautomator2 device actions."""

from __future__ import annotations

import asyncio
import logging

from app.core.ai_agent import AIAction
from app.core.device_manager import DeviceManager, Device

logger = logging.getLogger(__name__)


class ActionExecutor:
    """Executes AI-determined actions on Android devices via uiautomator2."""

    def __init__(self, device_manager: DeviceManager):
        self.dm = device_manager
        self._u2_devices: dict[str, object] = {}  # lazy-loaded uiautomator2.Device handles
        self._last_clicked_element: dict[str, int | None] = {}

    async def _get_u2(self, device: Device):
        """Get or create a uiautomator2 device handle."""
        if device.adb_serial not in self._u2_devices:
            import uiautomator2 as u2
            d = u2.connect(device.adb_serial)
            self._u2_devices[device.adb_serial] = d
        return self._u2_devices[device.adb_serial]

    async def execute(self, device: Device, action: AIAction) -> bool:
        """Dispatch an AI action to the appropriate handler."""
        serial = device.adb_serial
        try:
            if action.action_type == "click":
                return await self._click(serial, action.params)
            elif action.action_type == "type":
                return await self._type_text(serial, action.params)
            elif action.action_type == "scroll":
                return await self._scroll(serial, action.params)
            elif action.action_type == "swipe":
                return await self._swipe(serial, action.params)
            elif action.action_type == "press_back":
                return await self._press_back(serial)
            elif action.action_type == "wait":
                return await self._wait(action.params)
            else:
                logger.warning("Unknown action type: %s", action.action_type)
                return False
        except Exception as e:
            logger.error("Action %s failed: %s", action.action_type, e)
            return False

    async def _click(self, serial: str, params: dict) -> bool:
        d = await self._get_u2_device_handle(serial)
        text = params.get("text")
        desc = params.get("desc")
        rid = params.get("resource_id")
        element_index = params.get("element_index")
        x = params.get("x")
        y = params.get("y")
        bounds = params.get("bounds")

        # Prefer clicking by text or resource_id (more reliable than index)
        if text:
            el = d(text=text)
            if await self._run_async(el.click):
                self._last_clicked_element[serial] = None
                return True

        if desc:
            el = d(description=desc)
            if await self._run_async(el.click):
                self._last_clicked_element[serial] = None
                return True

        if rid:
            el = d(resourceId=rid)
            if await self._run_async(el.click):
                self._last_clicked_element[serial] = None
                return True

        if x is not None and y is not None:
            if await self._run_async(d.click, int(x), int(y)):
                self._last_clicked_element[serial] = None
                return True

        if bounds and len(bounds) == 4:
            left, top, right, bottom = [int(v) for v in bounds]
            cx = (left + right) // 2
            cy = (top + bottom) // 2
            if await self._run_async(d.click, cx, cy):
                self._last_clicked_element[serial] = None
                return True

        if element_index is not None:
            # Click by coordinates from UI tree bounds (fallback)
            # The element_index from the AI refers to our parsed tree, not uiautomator2
            # We fall back to clicking by instance
            el = d(clickable=True)[element_index] if element_index > 0 else d(clickable=True)[0]
            if await self._run_async(el.click):
                self._last_clicked_element[serial] = element_index
                return True

        logger.warning("Click failed: no matching element for params=%s", params)
        return False

    async def _type_text(self, serial: str, params: dict) -> bool:
        d = await self._get_u2_device_handle(serial)
        text = params.get("text", "")
        if text:
            await self._run_async(d.send_keys, text)
            return True
        return False

    async def _scroll(self, serial: str, params: dict) -> bool:
        d = await self._get_u2_device_handle(serial)
        direction = params.get("direction", "down")
        element_index = params.get("element_index")

        if element_index is not None:
            try:
                el = d(scrollable=True)[0]
                if direction == "down":
                    await self._run_async(el.scroll.forward)
                else:
                    await self._run_async(el.scroll.backward)
                return True
            except Exception:
                pass

        # Fallback: swipe the screen
        if direction in ("down", "up"):
            await self._run_async(d.swipe, 540, 1200, 540, 400, 0.3)
        elif direction in ("left", "right"):
            await self._run_async(d.swipe, 900, 1000, 200, 1000, 0.3)
        return True

    async def _swipe(self, serial: str, params: dict) -> bool:
        d = await self._get_u2_device_handle(serial)
        direction = params.get("direction", "left")
        if direction == "left":
            await self._run_async(d.swipe, 900, 1000, 200, 1000, 0.2)
        elif direction == "right":
            await self._run_async(d.swipe, 200, 1000, 900, 1000, 0.2)
        elif direction == "up":
            await self._run_async(d.swipe, 540, 1200, 540, 400, 0.2)
        elif direction == "down":
            await self._run_async(d.swipe, 540, 400, 540, 1200, 0.2)
        return True

    async def _press_back(self, serial: str) -> bool:
        d = await self._get_u2_device_handle(serial)
        await self._run_async(d.press, "back")
        return True

    async def _wait(self, params: dict) -> bool:
        seconds = min(params.get("seconds", 1), 10)
        await asyncio.sleep(seconds)
        return True

    async def _get_u2_device_handle(self, serial: str):
        # Find the device by serial
        for dev in self.dm.list_all():
            if dev.adb_serial == serial:
                return await self._get_u2(dev)
        raise ValueError(f"Device {serial} not found in device manager")

    @staticmethod
    async def _run_async(func, *args):
        """Run a uiautomator2 call in a thread (it's blocking)."""
        return await asyncio.to_thread(func, *args)

    async def get_ui_hierarchy(self, device: Device) -> str:
        """Get the current UI hierarchy XML from the device."""
        d = await self._get_u2(device)
        xml = await self._run_async(d.dump_hierarchy)
        return xml
