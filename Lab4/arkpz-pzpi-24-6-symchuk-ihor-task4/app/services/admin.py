"""Адміністративні функції: аудит, налаштування, статистика."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models, schemas


def write_audit(
    db: Session,
    user_id: int | None,
    action: str,
    entity: str,
    entity_id: int | None = None,
    details: str = "",
    commit: bool = True,
) -> models.AuditLog:
    record = models.AuditLog(
        user_id=user_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        details=details,
    )
    db.add(record)
    if commit:
        db.commit()
        db.refresh(record)
    return record


def list_audit(db: Session, limit: int = 100) -> list[models.AuditLog]:
    return list(
        db.scalars(select(models.AuditLog).order_by(models.AuditLog.created_at.desc()).limit(limit)).all()
    )


def get_setting(db: Session, key: str, default: str | None = None) -> str | None:
    item = db.get(models.Setting, key)
    return item.value if item else default


def set_setting(db: Session, key: str, value: str) -> models.Setting:
    item = db.get(models.Setting, key)
    if item is None:
        item = models.Setting(key=key, value=value)
        db.add(item)
    else:
        item.value = value
    db.commit()
    db.refresh(item)
    return item


def list_settings(db: Session) -> list[models.Setting]:
    return list(db.scalars(select(models.Setting).order_by(models.Setting.key)).all())


def system_stats(db: Session) -> schemas.SystemStats:
    open_alerts = db.scalar(
        select(func.count(models.Alert.id)).where(models.Alert.resolved_at.is_(None))
    )
    return schemas.SystemStats(
        users=db.scalar(select(func.count(models.User.id))) or 0,
        buildings=db.scalar(select(func.count(models.Building.id))) or 0,
        devices=db.scalar(select(func.count(models.Device.id))) or 0,
        measurements=db.scalar(select(func.count(models.Measurement.id))) or 0,
        open_alerts=open_alerts or 0,
    )
