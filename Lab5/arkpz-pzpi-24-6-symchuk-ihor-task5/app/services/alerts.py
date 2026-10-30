"""Правила формування та закриття оповіщень."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import HIGH_LOAD_KWH, OFFLINE_MINUTES
from app.services import analytics


def _has_open_alert(db: Session, building_id: int, rule_type: str, device_id: int | None) -> bool:
    stmt = (
        select(models.Alert)
        .where(models.Alert.building_id == building_id)
        .where(models.Alert.rule_type == rule_type)
        .where(models.Alert.resolved_at.is_(None))
    )
    if device_id is None:
        stmt = stmt.where(models.Alert.device_id.is_(None))
    else:
        stmt = stmt.where(models.Alert.device_id == device_id)
    return db.scalar(stmt) is not None


def _raise_alert(
    db: Session,
    building_id: int,
    device_id: int | None,
    rule_type: str,
    severity: str,
    message: str,
) -> models.Alert | None:
    if _has_open_alert(db, building_id, rule_type, device_id):
        return None
    alert = models.Alert(
        building_id=building_id,
        device_id=device_id,
        rule_type=rule_type,
        severity=severity,
        message=message,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def evaluate_building(db: Session, building_id: int) -> list[schemas.AlertOut]:
    created: list[models.Alert] = []
    today = dt.date.today()
    total = analytics.daily_total(db, building_id, today)
    if total > HIGH_LOAD_KWH:
        alert = _raise_alert(
            db,
            building_id,
            None,
            "high_daily_load",
            "critical",
            f"Добове споживання {total} кВт·год перевищує поріг {HIGH_LOAD_KWH} кВт·год",
        )
        if alert:
            created.append(alert)

    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    devices = db.scalars(
        select(models.Device).where(models.Device.building_id == building_id)
    ).all()
    for device in devices:
        if device.last_seen_at and (now - device.last_seen_at).total_seconds() > OFFLINE_MINUTES * 60:
            alert = _raise_alert(
                db,
                building_id,
                device.id,
                "device_offline",
                "warning",
                f"Пристрій {device.serial_number} не передавав дані понад {OFFLINE_MINUTES} хв",
            )
            if alert:
                created.append(alert)
        for anomaly in analytics.detect_anomalies(db, device.id)[:1]:
            alert = _raise_alert(
                db,
                building_id,
                device.id,
                "consumption_anomaly",
                "warning",
                f"Аномальне споживання {anomaly.value} кВт·год (z={anomaly.z_score})",
            )
            if alert:
                created.append(alert)

    return [schemas.AlertOut.model_validate(item) for item in created]


def list_alerts(
    db: Session, building_id: int | None = None, only_open: bool = False
) -> list[models.Alert]:
    stmt = select(models.Alert).order_by(models.Alert.created_at.desc())
    if building_id is not None:
        stmt = stmt.where(models.Alert.building_id == building_id)
    if only_open:
        stmt = stmt.where(models.Alert.resolved_at.is_(None))
    return list(db.scalars(stmt).all())


def resolve_alert(db: Session, alert: models.Alert) -> models.Alert:
    alert.resolved_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(alert)
    return alert
