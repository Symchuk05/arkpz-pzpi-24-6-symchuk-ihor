"""Pydantic-схеми запитів і відповідей."""
from __future__ import annotations

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["admin", "analyst", "operator"] = "operator"


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=3, max_length=255)
    role: Optional[Literal["admin", "analyst", "operator"]] = None
    is_active: Optional[bool] = None


class UserOut(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: dt.datetime


class BuildingCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    address: str = Field(min_length=3, max_length=255)
    city: str = Field(default="Харків", max_length=128)
    timezone: str = Field(default="Europe/Kyiv", max_length=64)
    area_m2: float = Field(default=0.0, ge=0.0)


class BuildingUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    address: Optional[str] = Field(default=None, min_length=3, max_length=255)
    city: Optional[str] = None
    area_m2: Optional[float] = Field(default=None, ge=0.0)


class BuildingOut(ORMModel):
    id: int
    name: str
    address: str
    city: str
    timezone: str
    area_m2: float
    created_at: dt.datetime


class DeviceCreate(BaseModel):
    building_id: int
    serial_number: str = Field(min_length=3, max_length=128)
    device_type: Literal["meter", "sensor", "gateway"] = "meter"
    unit: str = Field(default="kWh", max_length=16)


class DeviceOut(ORMModel):
    id: int
    building_id: int
    serial_number: str
    device_type: str
    unit: str
    status: str
    installed_at: dt.datetime
    last_seen_at: Optional[dt.datetime]


class MeasurementCreate(BaseModel):
    device_id: int
    value: float
    measured_at: Optional[dt.datetime] = None
    quality_flag: Literal["ok", "estimated", "invalid"] = "ok"


class MeasurementOut(ORMModel):
    id: int
    device_id: int
    measured_at: dt.datetime
    value: float
    quality_flag: str


class MeasurementBatch(BaseModel):
    items: list[MeasurementCreate] = Field(min_length=1, max_length=1000)


class AlertOut(ORMModel):
    id: int
    building_id: int
    device_id: Optional[int]
    rule_type: str
    severity: str
    message: str
    created_at: dt.datetime
    resolved_at: Optional[dt.datetime]


class ConsumptionPoint(BaseModel):
    period: str
    total_kwh: float
    samples: int


class ConsumptionReport(BaseModel):
    building_id: int
    from_date: dt.date
    to_date: dt.date
    total_kwh: float
    average_kwh: float
    points: list[ConsumptionPoint]


class AnomalyOut(BaseModel):
    measurement_id: int
    device_id: int
    measured_at: dt.datetime
    value: float
    z_score: float
    reason: str


class SettingUpdate(BaseModel):
    value: str = Field(min_length=1, max_length=255)


class SettingOut(ORMModel):
    key: str
    value: str
    updated_at: dt.datetime


class AuditOut(ORMModel):
    id: int
    user_id: Optional[int]
    action: str
    entity: str
    entity_id: Optional[int]
    details: str
    created_at: dt.datetime


class SystemStats(BaseModel):
    users: int
    buildings: int
    devices: int
    measurements: int
    open_alerts: int
