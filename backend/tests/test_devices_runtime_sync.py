import pytest

from app.api.devices import sync_runtime_device_registration, sync_runtime_device_removal
from app.models import Device


class FakeRuntimeDeviceManager:
    def __init__(self):
        self.registered = []
        self.unregistered = []
        self.connected = []

    def register(self, device):
        self.registered.append(device)

    async def connect(self, device_id):
        self.connected.append(device_id)
        return True

    def unregister(self, device_id):
        self.unregistered.append(device_id)


@pytest.mark.asyncio
async def test_sync_runtime_device_registration_registers_and_connects():
    runtime = FakeRuntimeDeviceManager()
    device = Device(
        device_id="c4bcd7ad",
        name="Phone",
        device_type="physical",
        adb_host=None,
        avd_name=None,
    )

    await sync_runtime_device_registration(runtime, device)

    assert len(runtime.registered) == 1
    assert runtime.registered[0].adb_serial == "c4bcd7ad"
    assert runtime.connected == ["c4bcd7ad"]


@pytest.mark.asyncio
async def test_sync_runtime_device_removal_unregisters_runtime_device():
    runtime = FakeRuntimeDeviceManager()

    await sync_runtime_device_removal(runtime, "c4bcd7ad")

    assert runtime.unregistered == ["c4bcd7ad"]
