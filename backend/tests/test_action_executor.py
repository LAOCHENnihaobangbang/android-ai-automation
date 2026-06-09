import pytest

from app.core.action_executor import ActionExecutor
from app.core.ai_agent import AIAction


class FakeU2Device:
    def __init__(self):
        self.clicked = []

    def click(self, x, y):
        self.clicked.append((x, y))
        return True


@pytest.mark.asyncio
async def test_click_uses_explicit_coordinates_when_available():
    executor = ActionExecutor(device_manager=None)
    fake = FakeU2Device()

    async def get_fake_u2(serial):
        return fake

    executor._get_u2_device_handle = get_fake_u2

    ok = await executor.execute(
        device=type("Device", (), {"adb_serial": "phone-1"})(),
        action=AIAction(action_type="click", params={"x": 120, "y": 340}),
    )

    assert ok is True
    assert fake.clicked == [(120, 340)]


@pytest.mark.asyncio
async def test_click_uses_bounds_center_when_coordinates_are_missing():
    executor = ActionExecutor(device_manager=None)
    fake = FakeU2Device()

    async def get_fake_u2(serial):
        return fake

    executor._get_u2_device_handle = get_fake_u2

    ok = await executor.execute(
        device=type("Device", (), {"adb_serial": "phone-1"})(),
        action=AIAction(action_type="click", params={"bounds": [10, 20, 110, 220]}),
    )

    assert ok is True
    assert fake.clicked == [(60, 120)]
