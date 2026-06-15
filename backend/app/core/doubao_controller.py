"""Doubao App Controller for Android phone.

Controls the Doubao (豆包) app on a physical Android phone via uiautomator2.
Sends Douyin share links + analysis prompts to Doubao's expert mode,
waits for the AI response, and extracts the response text from the UI tree.

Usage:
    controller = DoubaoController()
    report = await controller.analyze(
        serial="c4bcd7ad",
        share_link="https://v.douyin.com/xxx/",
        prompt_text="请分析这个视频...",
    )
    # report is a string containing Doubao's analysis
"""

from __future__ import annotations

import asyncio
import logging
import time
from xml.etree import ElementTree as ET

import uiautomator2 as u2

logger = logging.getLogger(__name__)

DOUBAO_PACKAGE = "com.larus.nova"
DOUBAO_ACTIVITY = "com.larus.bmhome.chat.ChatActivity"
INPUT_RESOURCE_ID = "com.larus.nova:id/input_text"
EXPERT_TAB_TEXT = "专家"
EXPERT_TAB_RESOURCE_ID = "com.larus.nova:id/tv_item_name"

# Timing
APP_LOAD_WAIT_SEC = 8.0
RESPONSE_POLL_INTERVAL_SEC = 3.0
RESPONSE_MAX_WAIT_SEC = 300.0
POST_INPUT_DELAY_SEC = 0.8


class DoubaoController:
    """Controls the Doubao app on a connected Android phone."""

    def __init__(self, adb_path: str = "adb"):
        self.adb_path = adb_path

    async def analyze(
        self,
        serial: str,
        share_link: str,
        prompt_text: str,
    ) -> str:
        """Send a share link + prompt to Doubao and return the analysis.

        Args:
            serial: ADB device serial
            share_link: Douyin share link (e.g., https://v.douyin.com/xxx/)
            prompt_text: Analysis prompt template text

        Returns:
            Doubao's analysis response text
        """
        device = await asyncio.to_thread(lambda: u2.connect(serial))
        logger.info("DoubaoController: connected to %s", serial)

        try:
            # 1. Launch Doubao
            await self._launch(device)

            # 2. Navigate to chat screen (cold start shows home screen)
            await self._ensure_chat_screen(device)

            # 3. Count existing TextViews before sending (baseline)
            before_count = await self._count_textviews(device)

            # 4. Compose and send the message
            await self._send_message(device, share_link, prompt_text)

            # 5. Wait for response
            response = await self._wait_for_response(device, before_count)
            return response

        finally:
            logger.info("DoubaoController: analysis complete")

    async def _launch(self, device: u2.Device) -> None:
        """Launch Doubao app and wait for it to load."""
        current = await asyncio.to_thread(device.app_current)
        pkg = current.get("package", "")
        if pkg == DOUBAO_PACKAGE:
            logger.info("Doubao already in foreground")
            return

        logger.info("Launching Doubao...")
        # Use monkey for reliable launch (app_start may fail on MIUI)
        await asyncio.to_thread(
            device.shell,
            f"monkey -p {DOUBAO_PACKAGE} -c android.intent.category.LAUNCHER 1"
        )
        await asyncio.sleep(APP_LOAD_WAIT_SEC)

        # Verify app loaded
        for _ in range(5):
            current = await asyncio.to_thread(device.app_current)
            if current.get("package") == DOUBAO_PACKAGE:
                logger.info("Doubao launched successfully")
                return
            await asyncio.sleep(1.0)

        raise RuntimeError("Doubao app did not start")

    async def _ensure_chat_screen(self, device: u2.Device) -> None:
        """Ensure we are in a fresh chat conversation.

        Flow:
          1. If input_text visible (warm start): press Back, create new chat
          2. If no input_text (cold start): tap center-bottom to enter chat,
             then press Back, create new chat
        """
        input_field = device(resourceId=INPUT_RESOURCE_ID)
        warm_start = await asyncio.to_thread(input_field.exists)

        if not warm_start:
            # Cold start: app shows home/discover screen
            logger.info("Cold start detected, entering chat screen...")
            await asyncio.to_thread(device.click, 540, 1800)
            await asyncio.sleep(3.0)

            for _ in range(5):
                if await asyncio.to_thread(input_field.exists):
                    break
                await asyncio.sleep(2.0)

        # Now we are in a chat. Go back to conversation list.
        logger.info("Navigating to conversation list...")
        await asyncio.to_thread(device.press, "back")
        await asyncio.sleep(2.0)

        # Click "创建新对话" (new conversation button)
        new_btn = device(description="创建新对话")
        if await asyncio.to_thread(new_btn.exists):
            await asyncio.to_thread(new_btn.click)
        else:
            # Fallback: coordinate click at known position
            await asyncio.to_thread(device.click, 997, 194)
        await asyncio.sleep(3.0)

        # Verify input field is ready
        for _ in range(5):
            if await asyncio.to_thread(input_field.exists):
                logger.info("New conversation ready")
                return
            await asyncio.sleep(2.0)

        logger.warning("Could not create new conversation")

    async def _send_message(
        self,
        device: u2.Device,
        share_link: str,
        prompt_text: str,
    ) -> None:
        """Type/paste the share link and prompt into Doubao and send."""
        # Focus the input field (retry up to 5 times for cold start)
        input_field = device(resourceId=INPUT_RESOURCE_ID)
        for attempt in range(5):
            if await asyncio.to_thread(input_field.exists):
                break
            logger.info("Waiting for input field to appear (attempt %d/5)...", attempt + 1)
            await asyncio.sleep(2.0)

        if not await asyncio.to_thread(input_field.exists):
            raise RuntimeError("Could not find Doubao input field after retries")

        await asyncio.to_thread(input_field.click)
        await asyncio.sleep(POST_INPUT_DELAY_SEC)

        # Clear any existing text
        await asyncio.to_thread(input_field.clear_text)
        await asyncio.sleep(0.3)

        # Type the share link (using send_keys, more reliable than clipboard on MIUI)
        await asyncio.to_thread(device.send_keys, share_link)
        await asyncio.sleep(POST_INPUT_DELAY_SEC)

        # Type a separator
        await asyncio.to_thread(device.send_keys, "\n\n")
        await asyncio.sleep(0.3)

        # Type the prompt in chunks to avoid IME buffer issues
        chunk_size = 500
        for i in range(0, len(prompt_text), chunk_size):
            chunk = prompt_text[i:i + chunk_size]
            await asyncio.to_thread(device.send_keys, chunk)
            await asyncio.sleep(0.2)

        await asyncio.sleep(0.5)

        # Click the send button (action_send) 
        send_btn = device(resourceId="com.larus.nova:id/action_send")
        if await asyncio.to_thread(send_btn.exists):
            await asyncio.to_thread(send_btn.click)
        else:
            # Fallback: coordinate click at known position
            await asyncio.to_thread(device.click, 986, 2131)
        logger.info("Message sent to Doubao (via send button)")
        await asyncio.sleep(2.0)

    async def _wait_for_response(
        self,
        device: u2.Device,
        before_count: int,
    ) -> str:
        """Poll the UI tree until a new Doubao response appears."""
        logger.info("Waiting for Doubao response...")
        start = time.time()

        while time.time() - start < RESPONSE_MAX_WAIT_SEC:
            await asyncio.sleep(RESPONSE_POLL_INTERVAL_SEC)

            xml = await asyncio.to_thread(device.dump_hierarchy)
            response = self._extract_response_from_xml(xml)

            if response and len(response) > 50:
                logger.info("Response detected (%d chars)", len(response))
                return response

        # Final attempt: extract whatever is on screen
        xml = await asyncio.to_thread(device.dump_hierarchy)
        final = self._extract_response_from_xml(xml)
        if final:
            logger.info("Response found on final check (%d chars)", len(final))
            return final

        logger.warning("Timed out waiting for Doubao response")
        return ""

    def _extract_response_from_xml(self, xml: str) -> str:
        """Extract the latest Doubao response text from the UI hierarchy."""
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return ""

        texts: list[str] = []
        for node in root.iter("node"):
            text = node.attrib.get("text", "")
            cls = node.attrib.get("class", "")

            if cls == "android.widget.TextView" and text:
                # Skip input field text, short labels, tab names, system text
                rid = node.attrib.get("resource-id", "")
                if "input_text" in rid:
                    continue
                # Skip the prompt text itself (it appears as a sent message)
                if text.startswith("https://v.douyin.com/") or text.startswith("http"):
                    continue
                # Filter: keep texts longer than 80 chars (real analysis responses are long)
                if len(text) >= 80:
                    texts.append(text)

        # Return the longest text (likely the full response)
        if texts:
            return max(texts, key=len)
        return ""

    async def _count_textviews(self, device: u2.Device) -> int:
        """Count TextViews in the current UI hierarchy."""
        xml = await asyncio.to_thread(device.dump_hierarchy)
        return self._count_textviews_from_xml(xml)

    @staticmethod
    def _count_textviews_from_xml(xml: str) -> int:
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return 0
        return sum(1 for node in root.iter("node")
                   if node.attrib.get("class") == "android.widget.TextView")

    @staticmethod
    def _bounds_center(bounds: str) -> tuple[int | None, int | None]:
        """Parse bounds like '[0,0][1080,2221]' and return center coordinates."""
        try:
            if "][" not in bounds:
                return None, None
            lt, rb = bounds.split("][")
            left, top = lt[1:].split(",")
            right, bottom = rb[:-1].split(",")
            return (int(left) + int(right)) // 2, (int(top) + int(bottom)) // 2
        except (ValueError, IndexError):
            return None, None


async def quick_test(serial: str) -> None:
    """Smoke test: send a simple query to Doubao and print the response."""
    ctrl = DoubaoController()
    result = await ctrl.analyze(
        serial=serial,
        share_link="https://v.douyin.com/Hwln7oG6voc/",
        prompt_text="请用一句话概括这个视频的核心内容。直接给出答案，不需要格式。",
    )
    print(f"Response ({len(result)} chars):\n{result[:500]}..." if len(result) > 500 else f"Response:\n{result}")


if __name__ == "__main__":
    import sys
    serial = sys.argv[1] if len(sys.argv) > 1 else "c4bcd7ad"
    asyncio.run(quick_test(serial))
