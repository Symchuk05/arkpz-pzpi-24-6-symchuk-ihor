from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles
from app.services import alerts as alerts_service

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
engineer = require_roles("admin", "analyst")


@router.get("", response_model=list[schemas.AlertOut], summary="List Alerts")
def list_alerts(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    only_open: bool = Query(default=False),
) -> list[models.Alert]:
    return crud.list_alerts(db, only_open)


@router.post("/run", response_model=list[schemas.AlertOut], summary="Run Alert Rules")
def run_rules(
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
    experiment_id: int | None = Query(default=None),
) -> list[models.Alert]:
    if experiment_id is not None:
        experiment = crud.get_experiment(db, experiment_id)
        if experiment is None:
            raise HTTPException(status_code=404, detail="Експеримент не знайдено")
        created = alerts_service.evaluate(db, experiment)
        crud.audit(db, actor, "evaluate", "alerts", experiment.id, f"створено {len(created)}")
        db.commit()
        return created
    created: list[models.Alert] = []
    for experiment in crud.list_experiments(db):
        if experiment.started_at is not None:
            created.extend(alerts_service.evaluate(db, experiment))
    crud.audit(db, actor, "evaluate", "alerts", None, f"створено {len(created)}")
    db.commit()
    return created


@router.post("/{alert_id}/resolve", response_model=schemas.AlertOut, summary="Resolve Alert")
def resolve_alert(
    alert_id: int,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Alert:
    alert = db.get(models.Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Оповіщення не знайдено")
    if alert.resolved_at is None:
        alert.resolved_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    crud.audit(db, actor, "resolve", "alert", alert.id, alert.rule_type)
    db.commit()
    db.refresh(alert)
    return alert
