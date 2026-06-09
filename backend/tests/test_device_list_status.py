from datetime import datetime, UTC

from app.api.devices import merge_runtime_status
from app.models import Device


class FakeRuntimeDevice:
    def __init__(self, status):
        self.status = status


class FakeRuntimeManager:
    def __init__(self, runtime_devices):
        self.runtime_devices = runtime_devices

    def get(self, device_id):
        return self.runtime_devices.get(device_id)


def test_merge_runtime_status_prefers_connected_runtime_status():
    db_device = Device(
        device_id="c4bcd7ad",
        name="Phone",
        device_type="physical",
        status="offline",
        last_seen_at=None,
    )
    runtime = FakeRuntimeManager({"c4bcd7ad": FakeRuntimeDevice("online")})

    merged = merge_runtime_status(runtime, [db_device])

    assert merged[0].status == "online"
    assert merged[0].last_seen_at is not None


def test_merge_runtime_status_keeps_database_status_without_runtime_device():
    timestamp = datetime.now(UTC)
    db_device = Device(
        device_id="c4bcd7ad",
        name="Phone",
        device_type="physical",
        status="offline",
        last_seen_at=timestamp,
    )

    merged = merge_runtime_status(FakeRuntimeManager({}), [db_device])

    assert merged[0].status == "offline"
    assert merged[0].last_seen_at == timestamp
