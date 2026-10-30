"""Аналітика споживання та аномалій."""
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import get_current_user
from app.services import analytics

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
CurrentUser = Annotated[object, Depends(get_current_user)]


@router.get("/consumption", response_model=schemas.ConsumptionReport)
def consumption(
    building_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
    period: str = Query(default="day", pattern="^(hour|day|month)$"),
    db: Session = Depends(get_db),
    _: CurrentUser = None,
):
    if crud.get_building(db, building_id) is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    date_to = date_to or date.today()
    date_from = date_from or (date_to - timedelta(days=7))
    return analytics.consumption_report(db, building_id, date_from, date_to, period)


@router.get("/anomalies", response_model=list[schemas.AnomalyOut])
def anomalies(
    device_id: int,
    threshold: float = Query(default=3.0, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
    _: CurrentUser = None,
):
    if crud.get_device(db, device_id) is None:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return analytics.detect_anomalies(db, device_id, threshold)


@router.get("/profile/{building_id}")
def load_profile(
    building_id: int,
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
    _: CurrentUser = None,
):
    if crud.get_building(db, building_id) is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    return analytics.building_load_profile(db, building_id, days)
