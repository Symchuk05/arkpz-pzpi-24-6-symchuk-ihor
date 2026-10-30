"""Приймання та перегляд вимірювань."""
from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import get_current_user

router = APIRouter(prefix="/api/measurements", tags=["measurements"])
CurrentUser = Annotated[object, Depends(get_current_user)]


@router.get("", response_model=list[schemas.MeasurementOut])
def list_measurements(
    device_id: Optional[int] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 500,
    db: Session = Depends(get_db),
    _: CurrentUser = None,
):
    return crud.list_measurements(db, device_id, date_from, date_to, limit)


@router.post("", response_model=schemas.MeasurementOut, status_code=201)
def create_measurement(
    payload: schemas.MeasurementCreate, db: Session = Depends(get_db), _: CurrentUser = None
):
    try:
        return crud.create_measurement(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/batch", response_model=list[schemas.MeasurementOut], status_code=201)
def create_batch(
    payload: schemas.MeasurementBatch, db: Session = Depends(get_db), _: CurrentUser = None
):
    created = []
    for item in payload.items:
        try:
            created.append(crud.create_measurement(db, item))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return created
