"""CRUD пристроїв обліку."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import get_current_user
from app.services import admin as admin_service

router = APIRouter(prefix="/api/devices", tags=["devices"])
CurrentUser = Annotated[object, Depends(get_current_user)]


@router.get("", response_model=list[schemas.DeviceOut])
def list_devices(
    building_id: Optional[int] = None, db: Session = Depends(get_db), _: CurrentUser = None
):
    return crud.list_devices(db, building_id)


@router.post("", response_model=schemas.DeviceOut, status_code=201)
def create_device(
    payload: schemas.DeviceCreate, db: Session = Depends(get_db), user: CurrentUser = None
):
    if crud.get_building(db, payload.building_id) is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    device = crud.create_device(db, payload)
    admin_service.write_audit(db, user.id, "create", "device", device.id, device.serial_number)
    return device


@router.get("/{device_id}", response_model=schemas.DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db), _: CurrentUser = None):
    device = crud.get_device(db, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return device
