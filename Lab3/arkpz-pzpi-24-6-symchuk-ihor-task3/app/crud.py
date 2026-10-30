"""CRUD-операції рівня доступу до даних."""
from __future__ import annotations

import datetime as dt
from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.security import hash_password


def create_user(db: Session, payload: schemas.UserCreate) -> models.User:
    user = models.User(
        email=str(payload.email).lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.scalar(select(models.User).where(models.User.email == email.lower()))


def list_users(db: Session) -> Sequence[models.User]:
    return db.scalars(select(models.User).order_by(models.User.id)).all()


def create_building(db: Session, payload: schemas.BuildingCreate) -> models.Building:
    building = models.Building(**payload.model_dump())
    db.add(building)
    db.commit()
    db.refresh(building)
    return building


def list_buildings(db: Session) -> Sequence[models.Building]:
    return db.scalars(select(models.Building).order_by(models.Building.id)).all()


def get_building(db: Session, building_id: int) -> Optional[models.Building]:
    return db.get(models.Building, building_id)


def update_building(
    db: Session, building: models.Building, payload: schemas.BuildingUpdate
) -> models.Building:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(building, field, value)
    db.commit()
    db.refresh(building)
    return building


def delete_building(db: Session, building: models.Building) -> None:
    db.delete(building)
    db.commit()


def create_device(db: Session, payload: schemas.DeviceCreate) -> models.Device:
    device = models.Device(**payload.model_dump())
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def list_devices(db: Session, building_id: Optional[int] = None) -> Sequence[models.Device]:
    stmt = select(models.Device).order_by(models.Device.id)
    if building_id is not None:
        stmt = stmt.where(models.Device.building_id == building_id)
    return db.scalars(stmt).all()


def get_device(db: Session, device_id: int) -> Optional[models.Device]:
    return db.get(models.Device, device_id)


def create_measurement(db: Session, payload: schemas.MeasurementCreate) -> models.Measurement:
    device = get_device(db, payload.device_id)
    if device is None:
        raise ValueError("Пристрій не знайдено")
    measured_at = payload.measured_at or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    measurement = models.Measurement(
        device_id=payload.device_id,
        value=payload.value,
        measured_at=measured_at,
        quality_flag=payload.quality_flag,
    )
    device.last_seen_at = measured_at
    db.add(measurement)
    db.commit()
    db.refresh(measurement)
    return measurement


def list_measurements(
    db: Session,
    device_id: Optional[int] = None,
    date_from: Optional[dt.datetime] = None,
    date_to: Optional[dt.datetime] = None,
    limit: int = 500,
) -> Sequence[models.Measurement]:
    stmt = select(models.Measurement).order_by(models.Measurement.measured_at.desc()).limit(limit)
    if device_id is not None:
        stmt = stmt.where(models.Measurement.device_id == device_id)
    if date_from is not None:
        stmt = stmt.where(models.Measurement.measured_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(models.Measurement.measured_at <= date_to)
    return db.scalars(stmt).all()
