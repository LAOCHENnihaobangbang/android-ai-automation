from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import DeviceCreate, DeviceResponse
from app.models import Device
from app.services.task_service import DeviceService

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])


@router.get("", response_model=list[DeviceResponse])
async def list_devices(db: AsyncSession = Depends(get_db)):
    svc = DeviceService(db)
    devices = await svc.list_all()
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
    return DeviceResponse.model_validate(await svc.register(device))


@router.delete("/{device_id}", status_code=204)
async def remove_device(device_id: str, db: AsyncSession = Depends(get_db)):
    svc = DeviceService(db)
    await svc.remove(device_id)
