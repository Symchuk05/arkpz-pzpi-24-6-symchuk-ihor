"""Оповіщення та їх обробка."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.security import get_current_user
from app.services import admin as admin_service
from app.services import alerts as alert_service

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
CurrentUser = Annotated[object, Depends(get_current_user)]


@router.get("", response_model=list[schemas.AlertOut])
def list_alerts(
    building_id: Optional[int] = None,
    only_open: bool = False,
    db: Session = Depends(get_db),
    _: CurrentUser = None,
):
    return alert_service.list_alerts(db, building_id, only_open)


@router.post("/evaluate/{building_id}", response_model=list[schemas.AlertOut])
def evaluate(building_id: int, db: Session = Depends(get_db), user: CurrentUser = None):
    created = alert_service.evaluate_building(db, building_id)
    admin_service.write_audit(db, user.id, "evaluate", "building", building_id, f"created={len(created)}")
    return created


@router.post("/{alert_id}/resolve", response_model=schemas.AlertOut)
def resolve(alert_id: int, db: Session = Depends(get_db), user: CurrentUser = None):
    from app.models import Alert

    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Оповіщення не знайдено")
    resolved = alert_service.resolve_alert(db, alert)
    admin_service.write_audit(db, user.id, "resolve", "alert", alert_id)
    return resolved
