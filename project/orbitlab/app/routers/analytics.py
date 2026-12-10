from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user
from app.services import analytics, explain as explain_service

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _experiment(db: Session, experiment_id: int) -> models.Experiment:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    return experiment


@router.get("/balance", response_model=schemas.BalanceReport, summary="Energy Balance Report")
def balance(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    experiment_id: int = Query(gt=0),
    period: str = Query(default="5min", pattern="^(minute|5min|hour)$"),
) -> schemas.BalanceReport:
    experiment = _experiment(db, experiment_id)
    return analytics.balance_report(db, experiment, experiment.profile, period)


@router.get("/anomalies", response_model=list[schemas.AnomalyOut], summary="Consumption Anomalies")
def anomalies(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    experiment_id: int = Query(gt=0),
) -> list[schemas.AnomalyOut]:
    _experiment(db, experiment_id)
    return analytics.detect_anomalies(db, experiment_id)


@router.get("/summary", summary="Experiment Summary")
def summary(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    experiment_id: int = Query(gt=0),
) -> dict:
    experiment = _experiment(db, experiment_id)
    totals = analytics.experiment_totals(db, experiment_id)
    report = analytics.balance_report(db, experiment, experiment.profile, "5min")
    return {
        "experiment_id": experiment.id,
        "title": experiment.title,
        "status": experiment.status,
        **totals,
        "generation_wh": report.generation_wh,
        "deficit_pct": report.deficit_pct,
        "limits": {
            "current_a": experiment.limit_current_a,
            "temp_c": experiment.limit_temp_c,
            "deficit_pct": experiment.limit_deficit_pct,
        },
    }


@router.post("/explain", response_model=schemas.ExplainOut, summary="Explain Balance Deficit")
def explain(
    payload: schemas.ExplainRequest,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> schemas.ExplainOut:
    experiment = _experiment(db, payload.experiment_id)
    return explain_service.explain(db, experiment)
