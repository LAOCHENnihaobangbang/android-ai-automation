from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

import uiautomator2 as u2

from app.utils.adb_utils import list_adb_devices


DOUYIN_PACKAGE = "com.ss.android.ugc.aweme"
DETAIL_ACTIVITY_TOKEN = "detail.ultra.ui.UltraDetailActivity"
SEARCH_ACTIVITY_TOKEN = "search.activity.SearchResultActivity"


@dataclass
class DouyinPreflightReport:
    requested_serial: str
    adb_state: str | None
    current_package: str | None
    current_activity: str | None
    screen_stage: str
    ready: bool
    issues: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)


def classify_douyin_screen(
    package: str | None,
    activity: str | None,
    hierarchy_xml: str | None = None,
) -> str:
    if package != DOUYIN_PACKAGE:
        return "other_app"
    if activity and DETAIL_ACTIVITY_TOKEN in activity:
        return "detail"
    if activity and SEARCH_ACTIVITY_TOKEN in activity:
        return "search_results"
    if hierarchy_xml and _looks_like_single_video_feed(hierarchy_xml):
        return "detail"
    return "douyin_other"


def _looks_like_single_video_feed(xml: str) -> bool:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return False

    has_video_viewpager = False
    has_fullscreen_video_surface = False
    for node in root.iter("node"):
        rid = node.attrib.get("resource-id", "")
        desc = node.attrib.get("content-desc", "")
        bounds = node.attrib.get("bounds", "")
        if rid == "com.ss.android.ugc.aweme:id/viewpager" and desc == "视频":
            has_video_viewpager = True
        if rid == "com.ss.android.ugc.aweme:id/qcq" and bounds == "[0,0][1080,2221]":
            has_fullscreen_video_surface = True

    return has_video_viewpager and has_fullscreen_video_surface


def evaluate_douyin_preflight(
    adb_devices: list[dict],
    requested_serial: str,
    current_package: str | None,
    current_activity: str | None,
    hierarchy_xml: str | None = None,
) -> DouyinPreflightReport:
    adb_state = next(
        (device.get("state") for device in adb_devices if device.get("serial") == requested_serial),
        None,
    )
    screen_stage = classify_douyin_screen(current_package, current_activity, hierarchy_xml=hierarchy_xml)
    issues: list[str] = []
    next_steps: list[str] = []

    if adb_state != "device":
        issues.append("ADB device state is not ready")
        next_steps.append("Reconnect the phone, confirm USB debugging, and verify `adb devices -l` shows `device`.")

    if screen_stage == "other_app":
        issues.append("Current foreground app is not Douyin")
        next_steps.append("Launch Douyin before starting the collection task.")
    elif screen_stage == "search_results":
        issues.append("Still on Douyin search results, not a single-video detail page")
        next_steps.append("Tap into a single result first, then verify the detail activity before swiping.")
    elif screen_stage == "douyin_other":
        issues.append("Douyin is open but the current page is not the known search-results or detail page")
        next_steps.append("Check the current page and move to search results or a single-video detail page.")
    elif screen_stage == "detail":
        next_steps.append("Safe to start vertical swiping and read counts from the UI hierarchy.")

    ready = adb_state == "device" and screen_stage == "detail"
    return DouyinPreflightReport(
        requested_serial=requested_serial,
        adb_state=adb_state,
        current_package=current_package,
        current_activity=current_activity,
        screen_stage=screen_stage,
        ready=ready,
        issues=issues,
        next_steps=next_steps,
    )


async def run_douyin_preflight(
    requested_serial: str,
    current_package: str | None,
    current_activity: str | None,
    adb_path: str = "adb",
    hierarchy_xml: str | None = None,
) -> DouyinPreflightReport:
    adb_devices = await list_adb_devices(adb_path=adb_path)
    return evaluate_douyin_preflight(
        adb_devices=adb_devices,
        requested_serial=requested_serial,
        current_package=current_package,
        current_activity=current_activity,
        hierarchy_xml=hierarchy_xml,
    )


async def run_douyin_preflight_for_device(
    requested_serial: str,
    adb_path: str = "adb",
) -> DouyinPreflightReport:
    device = await asyncio.to_thread(lambda: u2.connect(requested_serial))
    current = await asyncio.to_thread(device.app_current)
    hierarchy_xml = await asyncio.to_thread(device.dump_hierarchy)
    return await run_douyin_preflight(
        requested_serial=requested_serial,
        current_package=current.get("package"),
        current_activity=current.get("activity"),
        adb_path=adb_path,
        hierarchy_xml=hierarchy_xml,
    )


def find_first_search_result_bounds(xml: str) -> list[int] | None:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None

    for node in root.iter("node"):
        rid = node.attrib.get("resource-id", "")
        bounds = node.attrib.get("bounds", "")
        if rid.endswith(":id/qcq") or rid == "com.ss.android.ugc.aweme:id/qcq":
            parsed = _parse_bounds(bounds)
            if parsed:
                return parsed
    return None


def _parse_bounds(bounds: str) -> list[int] | None:
    if not bounds.startswith("[") or "][" not in bounds:
        return None
    try:
        left_top, right_bottom = bounds.split("][")
        left, top = left_top[1:].split(",")
        right, bottom = right_bottom[:-1].split(",")
        return [int(left), int(top), int(right), int(bottom)]
    except (ValueError, IndexError):
        return None


async def launch_douyin_app(requested_serial: str) -> None:
    device = await asyncio.to_thread(lambda: u2.connect(requested_serial))
    await asyncio.to_thread(device.app_start, DOUYIN_PACKAGE, False)


async def open_single_video_from_search_results(requested_serial: str) -> bool:
    device = await asyncio.to_thread(lambda: u2.connect(requested_serial))
    xml = await asyncio.to_thread(device.dump_hierarchy)
    bounds = find_first_search_result_bounds(xml)

    if not bounds:
        await asyncio.to_thread(device.swipe, 540, 1850, 540, 1250, 0.2)
        await asyncio.sleep(1.2)
        xml = await asyncio.to_thread(device.dump_hierarchy)
        bounds = find_first_search_result_bounds(xml)

    if not bounds:
        return False

    left, top, right, bottom = bounds
    center_x = (left + right) // 2
    center_y = (top + bottom) // 2
    await asyncio.to_thread(device.click, center_x, center_y)
    return True


async def prepare_douyin_device_for_task(
    requested_serial: str,
    adb_path: str = "adb",
    state_reader=None,
    launcher=None,
    open_search_result=None,
    sleeper=None,
) -> DouyinPreflightReport:
    state_reader = state_reader or run_douyin_preflight_for_device
    launcher = launcher or launch_douyin_app
    open_search_result = open_search_result or open_single_video_from_search_results
    sleeper = sleeper or asyncio.sleep

    report = await state_reader(requested_serial=requested_serial, adb_path=adb_path)
    if report.ready:
        return report

    if report.screen_stage == "other_app":
        await launcher(requested_serial)
        for _ in range(3):
            await sleeper(2.0)
            report = await state_reader(requested_serial=requested_serial, adb_path=adb_path)
            if report.screen_stage != "other_app":
                break
        if report.ready:
            return report

    if report.screen_stage == "douyin_other":
        for _ in range(3):
            await sleeper(2.0)
            report = await state_reader(requested_serial=requested_serial, adb_path=adb_path)
            if report.screen_stage != "douyin_other":
                break
        if report.ready:
            return report

    if report.screen_stage == "search_results":
        opened = await open_search_result(requested_serial)
        if opened:
            await sleeper(2.0)
            report = await state_reader(requested_serial=requested_serial, adb_path=adb_path)

    return report
