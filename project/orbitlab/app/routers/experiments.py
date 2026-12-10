from __future__ import annotations

import datetime as dt
import random
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles
from app.services import synthetic

router = APIRouter(prefix="/api/experiments", tags=["experiments"])
engineer = require_roles("admin", "analyst")
any_operator = require_roles("admin", "analyst", "operator")


class SimulateRequest(BaseModel):
    samples: int = Field(default=20, ge=1, le=500)
    interval_seconds: int = Field(default=60, ge=1, le=3600)
    seed: int = Field(default=101, ge=0, le=10_000)


@router.get("", response_model=list[schemas.ExperimentOut], summary="List Experiments")
def list_experiments(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    mockup_id: int | None = Query(default=None),
) -> list[models.Experiment]:
    return crud.list_experiments(db, mockup_id)


@router.post("", response_model=schemas.ExperimentOut, status_code=201, summary="Create Experiment")
def create_experiment(
    payload: schemas.ExperimentCreate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Experiment:
    if crud.get_mockup(db, payload.mockup_id) is None:
        raise HTTPException(status_code=404, detail="Макет не знайдено")
    if db.get(models.Profile, payload.profile_id) is None:
        raise HTTPException(status_code=404, detail="Профіль не знайдено")
    experiment = crud.create_experiment(db, payload)
    crud.audit(db, actor, "create", "experiment", experiment.id, experiment.title)
    db.commit()
    return experiment


@router.get("/{experiment_id}", response_model=schemas.ExperimentOut, summary="Get Experiment")
def get_experiment(
    experiment_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> models.Experiment:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    return experiment


@router.post("/{experiment_id}/start", response_model=schemas.ExperimentOut, summary="Start Experiment")
def start_experiment(
    experiment_id: int,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(any_operator)],
) -> models.Experiment:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    experiment = crud.start_experiment(db, experiment)
    crud.audit(db, actor, "start", "experiment", experiment.id, experiment.title)
    db.commit()
    return experiment


@router.post("/{experiment_id}/finish", response_model=schemas.ExperimentOut, summary="Finish Experiment")
def finish_experiment(
    experiment_id: int,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(any_operator)],
) -> models.Experiment:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    experiment = crud.finish_experiment(db, experiment)
    crud.audit(db, actor, "finish", "experiment", experiment.id, experiment.title)
    db.commit()
    return experiment


@router.post(
    "/{experiment_id}/measurements",
    response_model=schemas.MeasurementOut,
    status_code=201,
    summary="Add Measurement",
)
def add_measurement(
    experiment_id: int,
    payload: schemas.MeasurementIn,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(any_operator)],
) -> models.Measurement:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    created = crud.add_measurements(db, experiment, [payload])
    if payload.source != "manual":
        crud.touch_channels(db, experiment.mockup_id, models.utcnow())
    return created[0]


@router.post(
    "/{experiment_id}/measurements/batch",
    response_model=list[schemas.MeasurementOut],
    status_code=201,
    summary="Add Measurement Batch",
)
def add_batch(
    experiment_id: int,
    payload: schemas.MeasurementBatch,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(any_operator)],
) -> list[models.Measurement]:
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    created = crud.add_measurements(db, experiment, payload.items)
    # Живість каналів підтверджує лише пакет від заліза чи емулятора зі своїм source.
    if any(item.source != "manual" for item in payload.items):
        crud.touch_channels(db, experiment.mockup_id, models.utcnow())
    return created


@router.post(
    "/{experiment_id}/simulate",
    response_model=list[schemas.MeasurementOut],
    status_code=201,
    summary="Simulate Synthetic Telemetry",
)
def simulate(
    experiment_id: int,
    payload: SimulateRequest,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(any_operator)],
) -> list[models.Measurement]:
    """Генерує синтетичні виміри за профілем джерела - телеметрія без заліза."""
    experiment = crud.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    profile = experiment.profile
    if experiment.started_at is None:
        experiment = crud.start_experiment(db, experiment)
    rng = random.Random(payload.seed)
    started = experiment.started_at or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    items: list[schemas.MeasurementIn] = []
    for index in range(payload.samples):
        moment = started + dt.timedelta(seconds=index * payload.interval_seconds)
        data = synthetic.sample(profile, experiment, moment, rng)
        items.append(schemas.MeasurementIn(**data))
    created = crud.add_measurements(db, experiment, items)
    # Серверний replay профілю не є пакетом від заліза: живість каналів він не підтверджує.
    crud.audit(db, actor, "simulate", "experiment", experiment.id, f"{len(created)} вимірів")
    db.commit()
    return created


@router.get(
    "/{experiment_id}/measurements",
    response_model=list[schemas.MeasurementOut],
    summary="List Measurements",
)
def list_measurements(
    experiment_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
    limit: int = Query(default=50, ge=1, le=500),
) -> list[models.Measurement]:
    if crud.get_experiment(db, experiment_id) is None:
        raise HTTPException(status_code=404, detail="Експеримент не знайдено")
    return crud.list_measurements(db, experiment_id, limit)
