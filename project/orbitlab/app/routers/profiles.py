from __future__ import annotations

import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/api/profiles", tags=["profiles"])
engineer = require_roles("admin", "analyst")


class ProfileGenerate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    source_kind: str = "solar"
    peak_power_w: float = Field(default=5.0, gt=0, le=1000)
    day_minutes: int = Field(default=720, ge=60, le=1440)


@router.get("", response_model=list[schemas.ProfileOut], summary="List Profiles")
def list_profiles(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> list[models.Profile]:
    return crud.list_profiles(db)


@router.post("", response_model=schemas.ProfileOut, status_code=201, summary="Create Profile")
def create_profile(
    payload: schemas.ProfileCreate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Profile:
    profile = crud.create_profile(db, payload)
    crud.audit(db, actor, "create", "profile", profile.id, profile.name)
    db.commit()
    return profile


@router.post("/generate", response_model=schemas.ProfileOut, status_code=201, summary="Generate Synthetic Profile")
def generate_profile(
    payload: ProfileGenerate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Profile:
    """Будує синтетичний профіль джерела: сонячний пік, батарея або стала мережа."""
    step = max(15, payload.day_minutes // 24)
    points: list[schemas.ProfilePoint] = []
    load_points: list[schemas.ProfilePoint] = []
    for minute in range(0, payload.day_minutes + 1, step):
        ratio = minute / payload.day_minutes
        if payload.source_kind == "solar":
            value = payload.peak_power_w * max(0.0, math.sin(math.pi * ratio)) ** 1.4
        elif payload.source_kind == "battery":
            value = payload.peak_power_w * max(0.0, 1.0 - ratio * 0.8)
        elif payload.source_kind == "hybrid":
            value = payload.peak_power_w * (0.55 + 0.45 * max(0.0, math.sin(math.pi * ratio)))
        else:
            value = payload.peak_power_w
        points.append(schemas.ProfilePoint(minute=minute, power_w=round(value, 3)))
        demand = 0.35 + 0.6 * ratio
        load_points.append(
            schemas.ProfilePoint(minute=minute, power_w=round(payload.peak_power_w * demand, 3))
        )
    profile = crud.create_profile(
        db,
        schemas.ProfileCreate(
            name=payload.name,
            source_kind=payload.source_kind,  # type: ignore[arg-type]
            description="Згенерований синтетичний профіль джерела енергії",
            peak_power_w=payload.peak_power_w,
            is_synthetic=True,
            points=points,
            load_points=load_points,
        ),
    )
    crud.audit(db, actor, "generate", "profile", profile.id, profile.name)
    db.commit()
    return profile


@router.get("/{profile_id}", response_model=schemas.ProfileOut, summary="Get Profile")
def get_profile(
    profile_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> models.Profile:
    profile = db.get(models.Profile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Профіль не знайдено")
    return profile
