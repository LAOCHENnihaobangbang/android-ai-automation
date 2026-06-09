import pytest

from app.core.douyin_preflight import (
    DouyinPreflightReport,
    classify_douyin_screen,
    evaluate_douyin_preflight,
    find_first_search_result_bounds,
    prepare_douyin_device_for_task,
)


def test_classify_douyin_screen_detects_single_video_detail():
    assert classify_douyin_screen(
        package="com.ss.android.ugc.aweme",
        activity="com.ss.android.ugc.aweme.detail.ultra.ui.UltraDetailActivity",
    ) == "detail"


def test_classify_douyin_screen_detects_search_results():
    assert classify_douyin_screen(
        package="com.ss.android.ugc.aweme",
        activity="com.ss.android.ugc.aweme.search.activity.SearchResultActivity",
    ) == "search_results"


def test_classify_douyin_screen_rejects_other_apps():
    assert classify_douyin_screen(
        package="com.miui.notes",
        activity="com.miui.notes.ui.NotesListActivity",
    ) == "other_app"


def test_classify_douyin_screen_uses_ui_markers_when_activity_is_still_splash():
    xml = """
    <hierarchy>
      <node resource-id="com.ss.android.ugc.aweme:id/viewpager" content-desc="视频" />
      <node resource-id="com.ss.android.ugc.aweme:id/qcq" bounds="[0,0][1080,2221]" />
    </hierarchy>
    """

    assert classify_douyin_screen(
        package="com.ss.android.ugc.aweme",
        activity=".splash.SplashActivity",
        hierarchy_xml=xml,
    ) == "detail"


def test_evaluate_douyin_preflight_reports_device_not_ready():
    report = evaluate_douyin_preflight(
        adb_devices=[{"serial": "c4bcd7ad", "state": "offline"}],
        requested_serial="c4bcd7ad",
        current_package="com.ss.android.ugc.aweme",
        current_activity="com.ss.android.ugc.aweme.detail.ultra.ui.UltraDetailActivity",
    )

    assert report.ready is False
    assert report.screen_stage == "detail"
    assert "ADB device state is not ready" in report.issues


def test_evaluate_douyin_preflight_reports_search_results_guidance():
    report = evaluate_douyin_preflight(
        adb_devices=[{"serial": "c4bcd7ad", "state": "device"}],
        requested_serial="c4bcd7ad",
        current_package="com.ss.android.ugc.aweme",
        current_activity="com.ss.android.ugc.aweme.search.activity.SearchResultActivity",
    )

    assert report.ready is False
    assert report.screen_stage == "search_results"
    assert any("Tap into a single result first" in hint for hint in report.next_steps)


def test_evaluate_douyin_preflight_reports_ready_on_detail_page():
    report = evaluate_douyin_preflight(
        adb_devices=[{"serial": "c4bcd7ad", "state": "device"}],
        requested_serial="c4bcd7ad",
        current_package="com.ss.android.ugc.aweme",
        current_activity="com.ss.android.ugc.aweme.detail.ultra.ui.UltraDetailActivity",
    )

    assert report.ready is True
    assert report.screen_stage == "detail"
    assert report.issues == []
    assert any("Safe to start vertical swiping" in hint for hint in report.next_steps)


def test_find_first_search_result_bounds_from_known_card_resource_id():
    xml = """
    <hierarchy>
      <node class="android.widget.FrameLayout">
        <node resource-id="com.ss.android.ugc.aweme:id/qcq" bounds="[120,1600][960,2140]" />
      </node>
    </hierarchy>
    """

    assert find_first_search_result_bounds(xml) == [120, 1600, 960, 2140]


@pytest.mark.asyncio
async def test_prepare_douyin_device_for_task_launches_douyin_when_other_app():
    launched = []
    slept = []
    reports = [
        DouyinPreflightReport(
            requested_serial="c4bcd7ad",
            adb_state="device",
            current_package="com.miui.notes",
            current_activity=".ui.activity.WebViewBrainActivity",
            screen_stage="other_app",
            ready=False,
            issues=["Current foreground app is not Douyin"],
            next_steps=["Launch Douyin before starting the collection task."],
        ),
        DouyinPreflightReport(
            requested_serial="c4bcd7ad",
            adb_state="device",
            current_package="com.ss.android.ugc.aweme",
            current_activity=".detail.ultra.ui.UltraDetailActivity",
            screen_stage="detail",
            ready=True,
            issues=[],
            next_steps=["Safe to start vertical swiping and read counts from the UI hierarchy."],
        ),
    ]

    async def fake_state_reader(*args, **kwargs):
        return reports.pop(0)

    async def fake_launcher(serial):
        launched.append(serial)

    async def fake_open_result(serial):
        raise AssertionError("search results opener should not run for other-app recovery")

    async def fake_sleep(seconds):
        slept.append(seconds)

    report = await prepare_douyin_device_for_task(
        requested_serial="c4bcd7ad",
        state_reader=fake_state_reader,
        launcher=fake_launcher,
        open_search_result=fake_open_result,
        sleeper=fake_sleep,
    )

    assert report.ready is True
    assert launched == ["c4bcd7ad"]
    assert slept


@pytest.mark.asyncio
async def test_prepare_douyin_device_for_task_opens_single_result_from_search_results():
    opened = []
    reports = [
        DouyinPreflightReport(
            requested_serial="c4bcd7ad",
            adb_state="device",
            current_package="com.ss.android.ugc.aweme",
            current_activity=".search.activity.SearchResultActivity",
            screen_stage="search_results",
            ready=False,
            issues=["Still on Douyin search results, not a single-video detail page"],
            next_steps=["Tap into a single result first, then verify the detail activity before swiping."],
        ),
        DouyinPreflightReport(
            requested_serial="c4bcd7ad",
            adb_state="device",
            current_package="com.ss.android.ugc.aweme",
            current_activity=".detail.ultra.ui.UltraDetailActivity",
            screen_stage="detail",
            ready=True,
            issues=[],
            next_steps=["Safe to start vertical swiping and read counts from the UI hierarchy."],
        ),
    ]

    async def fake_state_reader(*args, **kwargs):
        return reports.pop(0)

    async def fake_launcher(serial):
        raise AssertionError("launcher should not run when already in Douyin")

    async def fake_open_result(serial):
        opened.append(serial)
        return True

    async def fake_sleep(seconds):
        return None

    report = await prepare_douyin_device_for_task(
        requested_serial="c4bcd7ad",
        state_reader=fake_state_reader,
        launcher=fake_launcher,
        open_search_result=fake_open_result,
        sleeper=fake_sleep,
    )

    assert report.ready is True
    assert opened == ["c4bcd7ad"]
