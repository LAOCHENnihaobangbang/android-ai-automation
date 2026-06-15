"""Douyin video browser for physical Android phone.

Assembles the primitives from douyin_preflight.py and the runbook's
exact selectors/coordinates into a complete browsing session:
  1. Deep-link search for each keyword
  2. Enter single-video detail page
  3. Swipe through feed, extract metadata from UI tree
  4. Filter by likes/content hints
  5. Copy share link via share panel + MIUI clipboard
  6. Return list of discovered videos
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
import random
from urllib.parse import quote
from xml.etree import ElementTree as ET

import uiautomator2 as u2

from app.config import settings
from app.core.scheduler import VideoRule, DiscoveredVideo
from app.core.douyin_preflight import (
    DOUYIN_PACKAGE,
    DETAIL_ACTIVITY_TOKEN,
    SEARCH_ACTIVITY_TOKEN,
    classify_douyin_screen,
    prepare_douyin_device_for_task,
    open_single_video_from_search_results,
    launch_douyin_app,
)

logger = logging.getLogger(__name__)

# ── Known selectors from the runbook ──
SHARE_BUTTON_RESOURCE_ID = "com.ss.android.ugc.aweme:id/zk8"
SHARE_BUTTON_FALLBACK = (995, 1960)  # x, y
SHARE_LINK_FALLBACK = (1030, 2210)   # x, y

# MIUI clipboard selectors
MIUI_CLIPBOARD_TRIGGER = "com.miui.phrase:id/input_bottom_layout_right"
MIUI_CLIPBOARD_ENTRY = "com.miui.phrase:id/clipboard_text_item_top"

# Video data extraction patterns
LIKE_PATTERN = re.compile(r"(\d+\.?\d*)\s*(万|w|W)?")
DOUYIN_SHORT_LINK = re.compile(r"https?://v\.douyin\.com/\S+")

# ── Human-like timing bounds ──
REACTION_MIN_MS = 1200
REACTION_MAX_MS = 2800
SWIPE_PAUSE_SEC = 2.5
POST_ACTION_PAUSE_SEC = 1.8
SEARCH_RESULT_WAIT_SEC = 3.0
DETAIL_PAGE_WAIT_SEC = 2.5
CLIPBOARD_WAIT_SEC = 1.5


async def _human_delay(action_label: str = "") -> None:
    ms = random.uniform(REACTION_MIN_MS, REACTION_MAX_MS) / 1000.0
    if action_label:
        logger.debug("Waiting %.2fs before %s", ms, action_label)
    await asyncio.sleep(ms)


def _parse_likes_number(raw: str) -> int:
    """Parse Douyin-style like strings like '2.5万', '1.1万', '258.8万', '1141'."""
    match = LIKE_PATTERN.search(raw.replace(",", ""))
    if not match:
        return 0
    num = float(match.group(1))
    if match.group(2):  # 万
        num *= 10000
    return int(num)


def _extract_video_metadata(xml: str) -> dict:
    """Extract author, desc, and interaction counts from the UI tree.

    On the single-video detail page, these are exposed through button text
    or content-desc attributes in the hierarchy.
    """
    result: dict = {
        "author": "",
        "desc": "",
        "likes": "",
        "likes_num": 0,
        "comments": "",
        "favorites": "",
        "shares": "",
    }

    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return result

    # Collect all text and content-desc from clickable nodes
    texts: list[str] = []
    for node in root.iter("node"):
        rid = node.attrib.get("resource-id", "")
        text = node.attrib.get("text", "")
        desc = node.attrib.get("content-desc", "")
        clickable = node.attrib.get("clickable", "false")

        # Author: often appears as text on a focused element near the bottom-left
        if rid.endswith(":id/title") or rid.endswith(":id/author_name"):
            result["author"] = text or desc

        # Description: often in a text view with multi-line content
        if rid.endswith(":id/desc") or rid.endswith(":id/video_desc"):
            if text:
                result["desc"] = text

        # Collect all visible text for pattern matching
        if text and clickable == "true":
            texts.append(text)
        if desc:
            texts.append(desc)

    # Extract interaction counts from the collected texts
    # Douyin detail page shows: 点赞(count) 评论(count) 收藏(count) 分享(count)
    for i, t in enumerate(texts):
        if "赞" in t and not result["likes"]:
            result["likes"] = t
            result["likes_num"] = _parse_likes_number(t)
        elif "评论" in t and not result["comments"]:
            result["comments"] = t
        elif "收藏" in t and not result["favorites"]:
            result["favorites"] = t
        elif "分享" in t and not result["shares"]:
            result["shares"] = t

    # If author still empty, try broader search
    if not result["author"]:
        for node in root.iter("node"):
            text = node.attrib.get("text", "")
            desc = node.attrib.get("content-desc", "")
            focused = node.attrib.get("focused", "false")
            if focused == "true" and text and text.startswith("@"):
                result["author"] = text
                break
            if desc and desc.startswith("@") and len(desc) < 30:
                result["author"] = desc
                break

    return result


def _video_matches_rules(meta: dict, rule: VideoRule) -> bool:
    """Check whether extracted video metadata satisfies the rule."""
    # Likes threshold
    if rule.min_likes is not None and meta["likes_num"] < rule.min_likes:
        return False

    # Content hints: check description for any hint keyword
    if rule.content_hints:
        desc = meta.get("desc", "")
        if not any(hint in desc for hint in rule.content_hints):
            # Also check author name as fallback
            author = meta.get("author", "")
            if not any(hint in author for hint in rule.content_hints):
                return False

    return True


async def _deep_link_search(device: u2.Device, keyword: str) -> bool:
    """Open Douyin search via deep link. Returns True if search results appeared."""
    encoded = quote(keyword)
    uri = f"snssdk1128://search?keyword={encoded}"
    logger.info("Deep-link search: %s", keyword)

    await asyncio.to_thread(
        device.shell,
        f"am start -a android.intent.action.VIEW -d '{uri}'",
    )
    await asyncio.sleep(SEARCH_RESULT_WAIT_SEC)

    current = await asyncio.to_thread(device.app_current)
    activity = current.get("activity", "")
    return SEARCH_ACTIVITY_TOKEN in activity


async def _open_share_panel(device: u2.Device) -> bool:
    """Tap the share button on a single-video detail page."""
    await _human_delay("share panel open")

    # Try selector first
    try:
        share_btn = await asyncio.to_thread(
            device, **{"resourceId": SHARE_BUTTON_RESOURCE_ID}
        )
        # uiautomator2 selector usage
        btn = device(resourceId=SHARE_BUTTON_RESOURCE_ID)
        if await asyncio.to_thread(btn.exists):
            await asyncio.to_thread(btn.click)
            await asyncio.sleep(POST_ACTION_PAUSE_SEC)
            return True
    except Exception:
        pass

    # Fallback: coordinate tap
    x, y = SHARE_BUTTON_FALLBACK
    await asyncio.to_thread(device.click, x, y)
    await asyncio.sleep(POST_ACTION_PAUSE_SEC)
    return True


async def _tap_share_link(device: u2.Device) -> bool:
    """Tap 'Share Link' in the share sheet."""
    x, y = SHARE_LINK_FALLBACK
    await _human_delay("share link tap")
    await asyncio.to_thread(device.click, x, y)
    await asyncio.sleep(POST_ACTION_PAUSE_SEC)
    return True


async def _read_miui_clipboard(device: u2.Device) -> str | None:
    """Read the latest clipboard entry through MIUI's clipboard panel.

    Opens a text field, triggers the clipboard panel, reads the top entry,
    then dismisses.
    """
    try:
        # Get current UI to find a text field we can focus
        xml = await asyncio.to_thread(device.dump_hierarchy)
        root = ET.fromstring(xml)

        # Find any EditText to focus
        for node in root.iter("node"):
            cls = node.attrib.get("class", "")
            if "EditText" in cls:
                bounds = node.attrib.get("bounds", "")
                if bounds:
                    left, top, right, bottom = _parse_bounds_safe(bounds)
                    if left is not None:
                        cx = (left + right) // 2
                        cy = (top + bottom) // 2
                        await asyncio.to_thread(device.click, cx, cy)
                        await asyncio.sleep(0.5)
                        break

        # Open clipboard panel
        clipboard_trigger = device(resourceId=MIUI_CLIPBOARD_TRIGGER)
        if await asyncio.to_thread(clipboard_trigger.exists):
            await asyncio.to_thread(clipboard_trigger.click)
            await asyncio.sleep(CLIPBOARD_WAIT_SEC)

            # Read the top clipboard entry
            top_entry = device(resourceId=MIUI_CLIPBOARD_ENTRY)
            if await asyncio.to_thread(top_entry.exists):
                text = await asyncio.to_thread(top_entry.get_text)
                if text:
                    logger.info("Clipboard text: %s", text[:80])
                    return text

        # Fallback: read clipboard via adb shell (may not work on all devices)
        output = await asyncio.to_thread(
            device.shell, "cmd clipboard get 2>/dev/null || dumpsys clipboard"
        )
        if output and "No shell command" not in output:
            match = DOUYIN_SHORT_LINK.search(output)
            if match:
                return match.group(0)

        return None
    except Exception as exc:
        logger.warning("Clipboard read failed: %s", exc)
        return None


def _parse_bounds_safe(bounds: str) -> tuple[int | None, int | None, int | None, int | None]:
    """Parse bounds string like '[0,0][1080,2221]' safely."""
    try:
        if not bounds.startswith("[") or "][" not in bounds:
            return None, None, None, None
        left_top, right_bottom = bounds.split("][")
        left, top = left_top[1:].split(",")
        right, bottom = right_bottom[:-1].split(",")
        return int(left), int(top), int(right), int(bottom)
    except (ValueError, IndexError):
        return None, None, None, None


async def _swipe_to_next_video(device: u2.Device) -> bool:
    """Swipe up to go to the next video in the feed."""
    await _human_delay("swipe next video")
    # Swipe from lower-center upward
    await asyncio.to_thread(device.swipe, 540, 1800, 540, 600, 0.3)
    await asyncio.sleep(SWIPE_PAUSE_SEC)
    return True


async def _press_back(device: u2.Device) -> None:
    """Press back to exit share panel or return from search results."""
    await _human_delay("back")
    await asyncio.to_thread(device.press, "back")
    await asyncio.sleep(POST_ACTION_PAUSE_SEC)


class DouyinBrowser:
    """Browses Douyin on a physical phone, discovers videos matching rules."""

    def __init__(self, adb_path: str | None = None):
        self.adb_path = adb_path or settings.adb_path

    async def browse(
        self,
        serial: str,
        rule: VideoRule,
    ) -> list[DiscoveredVideo]:
        """Run a full browsing session for the given rule.

        Args:
            serial: ADB device serial (e.g., 'c4bcd7ad')
            rule: VideoRule with search keywords, min_likes, etc.

        Returns:
            List of discovered videos with share links.
        """
        discovered: list[DiscoveredVideo] = []
        seen_links: set[str] = set()

        device = await asyncio.to_thread(lambda: u2.connect(serial))
        logger.info("DouyinBrowser: connected to %s", serial)

        try:
            # Ensure Douyin is running and on the detail page
            report = await prepare_douyin_device_for_task(
                requested_serial=serial,
                adb_path=self.adb_path,
            )

            for keyword in rule.search_keywords:
                if len(discovered) >= rule.max_videos:
                    break

                logger.info("Searching: %s", keyword)
                await _deep_link_search(device, keyword)

                # Open first search result
                opened = await open_single_video_from_search_results(serial)
                if not opened:
                    logger.warning("Could not open search result for '%s'", keyword)
                    continue
                await asyncio.sleep(DETAIL_PAGE_WAIT_SEC)

                # Browse through the feed
                videos_checked = 0
                while len(discovered) < rule.max_videos and videos_checked < 50:
                    xml = await asyncio.to_thread(device.dump_hierarchy)
                    meta = _extract_video_metadata(xml)
                    videos_checked += 1

                    logger.debug(
                        "Video %d: author=%s likes=%s(%d) desc=%s",
                        videos_checked,
                        meta["author"],
                        meta["likes"],
                        meta["likes_num"],
                        meta["desc"][:50],
                    )

                    if _video_matches_rules(meta, rule):
                        # Open share panel and copy link
                        await _open_share_panel(device)
                        await _tap_share_link(device)

                        link_text = await _read_miui_clipboard(device)
                        link = ""
                        if link_text:
                            match = DOUYIN_SHORT_LINK.search(link_text)
                            if match:
                                link = match.group(0)
                            else:
                                # Try using the whole text if it looks like a URL
                                link = link_text.strip()

                        # Dismiss share panel
                        await _press_back(device)
                        await asyncio.sleep(0.8)

                        if link and link not in seen_links:
                            seen_links.add(link)
                            discovered.append(DiscoveredVideo(
                                author=meta["author"],
                                desc=meta["desc"],
                                likes=meta["likes"],
                                likes_num=meta["likes_num"],
                                link=link,
                                captured_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                            ))
                            logger.info(
                                "Discovered #%d: %s (likes=%d) %s",
                                len(discovered),
                                meta["author"],
                                meta["likes_num"],
                                link,
                            )

                    # Swipe to next video
                    await _swipe_to_next_video(device)

        except Exception:
            logger.exception("Browsing session failed for serial=%s", serial)
        finally:
            logger.info(
                "Browsing session complete: %d videos discovered out of %d checked",
                len(discovered),
                videos_checked if "videos_checked" in dir() else 0,
            )

        return discovered
