from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.security import hash_password


def audit(db: Session, user: models.User | None, action: str, entity: str, entity_id: int | None = None, details: str = "") -> None:
    db.add(
        models.AuditLog(
            user_id=user.id if user else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            details=details,
        )
    )


def create_user(db: Session, payload: schemas.UserCreate) -> models.User:
    user = models.User(
        email=str(payload.email),
        full_name=payload.full_name,
        role=payload.role,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user_by_email(db: Session, email: str) -> models.User | None:
    return db.scalar(select(models.User).where(models.User.email == email))


def create_mockup(db: Session, payload: schemas.MockupCreate) -> models.Mockup:
    mockup = models.Mockup(**payload.model_dump())
    db.add(mockup)
    db.commit()
    db.refresh(mockup)
    return mockup


def get_mockup(db: Session, mockup_id: int) -> models.Mockup | None:
    return db.get(models.Mockup, mockup_id)


def list_mockups(db: Session) -> list[models.Mockup]:
    return list(db.scalars(select(models.Mockup).order_by(models.Mockup.id)))


def add_channel(db: Session, mockup: models.Mockup, payload: schemas.ChannelCreate) -> models.Channel:
    channel = models.Channel(mockup_id=mockup.id, **payload.model_dump())
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return channel


def list_channels(db: Session, mockup_id: int) -> list[models.Channel]:
    return list(
        db.scalars(select(models.Channel).where(models.Channel.mockup_id == mockup_id).order_by(models.Channel.id))
    )


def create_profile(db: Session, payload: schemas.ProfileCreate) -> models.Profile:
    profile = models.Profile(
        name=payload.name,
        source_kind=payload.source_kind,
        description=payload.description,
        peak_power_w=payload.peak_power_w,
        is_synthetic=payload.is_synthetic,
        points=[p.model_dump() for p in payload.points],
        load_points=[p.model_dump() for p in payload.load_points],
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def list_profiles(db: Session) -> list[models.Profile]:
    return list(db.scalars(select(models.Profile).order_by(models.Profile.id)))


def create_experiment(db: Session, payload: schemas.ExperimentCreate) -> models.Experiment:
    experiment = models.Experiment(**payload.model_dump())
    db.add(experiment)
    db.commit()
    db.refresh(experiment)
    return experiment


def get_experiment(db: Session, experiment_id: int) -> models.Experiment | None:
    return db.get(models.Experiment, experiment_id)


def list_experiments(db: Session, mockup_id: int | None = None) -> list[models.Experiment]:
    stmt = select(models.Experiment).order_by(models.Experiment.id.desc())
    if mockup_id is not None:
        stmt = stmt.where(models.Experiment.mockup_id == mockup_id)
    return list(db.scalars(stmt))


def start_experiment(db: Session, experiment: models.Experiment) -> models.Experiment:
    experiment.status = "running"
    experiment.started_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(experiment)
    return experiment


def finish_experiment(db: Session, experiment: models.Experiment) -> models.Experiment:
    experiment.status = "finished"
    experiment.finished_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(experiment)
    return experiment


def add_measurements(db: Session, experiment: models.Experiment, items: list[schemas.MeasurementIn]) -> list[models.Measurement]:
    created: list[models.Measurement] = []
    started = experiment.started_at or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    for item in items:
        data = item.model_dump()
        moment = data.pop("measured_at") or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        if moment < started:
            moment = started
        measurement = models.Measurement(experiment_id=experiment.id, measured_at=moment, **data)
        db.add(measurement)
        created.append(measurement)
    db.commit()
    for measurement in created:
        db.refresh(measurement)
    return created


def touch_channels(db: Session, mockup_id: int, moment: dt.datetime) -> None:
    """Позначає живість фізичних каналів макета.

    Синтетичні канали не передають дані з заліза: їхні значення рахує сервер за
    профілем, тому пакет від ESP32 чи емулятора їх не "оживляє".
    """
    for channel in list_channels(db, mockup_id):
        if channel.is_synthetic:
            continue
        channel.last_seen_at = moment
        if channel.status == "offline":
            channel.status = "ok"
    db.commit()


def list_measurements(db: Session, experiment_id: int, limit: int = 200) -> list[models.Measurement]:
    return list(
        db.scalars(
            select(models.Measurement)
            .where(models.Measurement.experiment_id == experiment_id)
            .order_by(models.Measurement.measured_at.desc())
            .limit(limit)
        )
    )


def list_alerts(db: Session, only_open: bool = False) -> list[models.Alert]:
    stmt = select(models.Alert).order_by(models.Alert.id.desc())
    if only_open:
        stmt = stmt.where(models.Alert.resolved_at.is_(None))
    return list(db.scalars(stmt))
