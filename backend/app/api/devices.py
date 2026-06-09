import logging
from datetime import datetime, UTC

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import DeviceCreate, DeviceResponse
from app.models import Device
from app.services.task_service import DeviceService
from app.core.device_manager import Device as RuntimeDevice

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])


def merge_runtime_status(runtime_device_manager, devices: list[Device]) -> list[Device]:
    if not runtime_device_manager:
        return devices

    merged = []
    for device in devices:
        runtime_device = runtime_device_manager.get(device.device_id)
        if runtime_device:
            device.status = getattr(runtime_device.status, "value", str(runtime_device.status))
            device.last_seen_at = datetime.now(UTC)
        merged.append(device)
    return merged


async def sync_runtime_device_registration(runtime_device_manager, device: Device) -> None:
    if not runtime_device_manager:
        return

    runtime_device_manager.register(
        RuntimeDevice(
            device_id=device.device_id,
            name=device.name,
            device_type=device.device_type,
            adb_serial=device.device_id,
            adb_host=device.adb_host,
            avd_name=device.avd_name,
        )
    )
    try:
        await runtime_device_manager.connect(device.device_id)
    except Exception as exc:
        logger.warning("Could not connect runtime device %s: %s", device.device_id, exc)


async def sync_runtime_device_removal(runtime_device_manager, device_id: str) -> None:
    if not runtime_device_manager:
        return
    runtime_device_manager.unregister(device_id)


@router.get("", response_model=list[DeviceResponse])
async def list_devices(db: AsyncSession = Depends(get_db)):
    svc = DeviceService(db)
    devices = await svc.list_all()

    from app.main import device_manager

    devices = merge_runtime_status(device_manager, devices)
    return [DeviceResponse.model_validate(d) for d in devices]


@router.post("", response_model=DeviceResponse, status_code=201)
async def register_device(data: DeviceCreate, db: AsyncSession = Depends(get_db)):
    svc = DeviceService(db)
    device = Device(
        device_id=data.device_id,
        name=data.name,
        device_type=data.device_type,
        adb_host=data.adb_host,
        avd_name=data.avd_name,
    )
    saved = await svc.register(device)

    from app.main import device_manager

    await sync_runtime_device_registration(device_manager, saved)
    return DeviceResponse.model_validate(saved)


@router.delete("/{device_id}", status_code=204)
async def remove_device(device_id: str, db: AsyncSession = Depends(get_db)):
    svc = DeviceService(db)
    await svc.remove(device_id)

    from app.main import device_manager

    await sync_runtime_device_removal(device_manager, device_id)
