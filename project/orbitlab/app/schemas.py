from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "analyst", "operator"]
ChannelKind = Literal["current", "temperature", "led_load"]
SourceKind = Literal["solar", "battery", "grid", "hybrid"]
ExperimentStatus = Literal["planned", "running", "paused", "finished"]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=3, max_length=255)
    role: Role = "operator"


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None


class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_active: bool
    created_at: dt.datetime


class MockupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    serial_number: str = Field(min_length=3, max_length=128)
    board_revision: str = "rev C"
    location: str = "лабораторія"
    emission_factor: float = 0.0


class MockupUpdate(BaseModel):
    name: str | None = None
    board_revision: str | None = None
    location: str | None = None
    emission_factor: float | None = None
    is_active: bool | None = None


class MockupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    serial_number: str
    board_revision: str
    location: str
    emission_factor: float
    is_active: bool
    created_at: dt.datetime


class ChannelCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    kind: ChannelKind
    unit: str = Field(min_length=1, max_length=16)
    source_label: str = "фізичний датчик"
    is_synthetic: bool = False
    min_valid: float = 0.0
    max_valid: float = 100.0


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    mockup_id: int
    code: str
    kind: ChannelKind
    unit: str
    source_label: str
    is_synthetic: bool
    min_valid: float
    max_valid: float
    status: str
    last_seen_at: dt.datetime | None


class ProfilePoint(BaseModel):
    minute: int = Field(ge=0, le=24 * 60)
    power_w: float = Field(ge=0, le=1000)


class ProfileCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    source_kind: SourceKind = "solar"
    description: str = ""
    peak_power_w: float = Field(default=5.0, gt=0, le=1000)
    is_synthetic: bool = True
    points: list[ProfilePoint] = Field(min_length=2)
    load_points: list[ProfilePoint] = Field(default_factory=list)

    @field_validator("load_points")
    @classmethod
    def load_sorted_unique(cls, value: list[ProfilePoint]) -> list[ProfilePoint]:
        minutes = [p.minute for p in value]
        if minutes != sorted(minutes):
            raise ValueError("Точки навантаження мають бути впорядковані за хвилинами")
        if len(set(minutes)) != len(minutes):
            raise ValueError("Хвилини точок навантаження не мають повторюватися")
        return value

    @field_validator("points")
    @classmethod
    def sorted_unique(cls, value: list[ProfilePoint]) -> list[ProfilePoint]:
        minutes = [p.minute for p in value]
        if minutes != sorted(minutes):
            raise ValueError("Точки профілю мають бути впорядковані за хвилинами")
        if len(set(minutes)) != len(minutes):
            raise ValueError("Хвилини точок профілю не мають повторюватися")
        return value


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    source_kind: SourceKind
    description: str
    peak_power_w: float
    is_synthetic: bool
    points: list[ProfilePoint]
    load_points: list[ProfilePoint]
    created_at: dt.datetime


class ExperimentCreate(BaseModel):
    mockup_id: int
    profile_id: int
    title: str = Field(min_length=3, max_length=255)
    limit_current_a: float = Field(default=0.6, gt=0, le=10)
    limit_temp_c: float = Field(default=55.0, gt=0, le=200)
    limit_deficit_pct: float = Field(default=35.0, ge=0, le=100)


class ExperimentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    mockup_id: int
    profile_id: int
    title: str
    status: ExperimentStatus
    limit_current_a: float
    limit_temp_c: float
    limit_deficit_pct: float
    started_at: dt.datetime | None
    finished_at: dt.datetime | None
    created_at: dt.datetime


class MeasurementIn(BaseModel):
    current_a: float = Field(ge=0, le=50)
    temperature_c: float = Field(ge=-40, le=200)
    led_load_w: float = Field(ge=0, le=1000)
    measured_at: dt.datetime | None = None
    is_synthetic: bool = True
    quality_flag: Literal["ok", "suspect", "bad"] = "ok"
    source: str = Field(default="manual", max_length=64)


class MeasurementBatch(BaseModel):
    items: list[MeasurementIn] = Field(min_length=1, max_length=500)


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    experiment_id: int
    measured_at: dt.datetime
    current_a: float
    temperature_c: float
    led_load_w: float
    is_synthetic: bool
    quality_flag: str
    source: str


class BalancePoint(BaseModel):
    period: str
    generation_w: float
    consumption_w: float
    deficit_pct: float
    samples: int


class BalanceReport(BaseModel):
    experiment_id: int
    profile_id: int
    period: str
    generation_wh: float
    consumption_wh: float
    deficit_pct: float
    max_deficit_pct: float = 0.0
    points: list[BalancePoint]


class AnomalyOut(BaseModel):
    measurement_id: int
    experiment_id: int
    measured_at: dt.datetime
    led_load_w: float
    z_score: float
    reason: str


class ExplainRequest(BaseModel):
    experiment_id: int


class ExplainOut(BaseModel):
    experiment_id: int
    deficit_pct: float
    provider: Literal["llm", "rule-based"]
    summary: str
    factors: list[str]
    llm_model: str | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    mockup_id: int
    experiment_id: int | None
    rule_type: str
    severity: str
    message: str
    created_at: dt.datetime
    resolved_at: dt.datetime | None


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None
    action: str
    entity: str
    entity_id: int | None
    details: str
    created_at: dt.datetime


class SystemStats(BaseModel):
    users: int
    mockups: int
    channels: int
    profiles: int
    experiments: int
    measurements: int
    open_alerts: int
