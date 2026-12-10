from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import require_roles

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require_roles("admin")


@router.get("/stats", response_model=schemas.SystemStats, summary="System Stats")
def stats(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(admin_only)],
) -> schemas.SystemStats:
    count = lambda model: db.scalar(select(func.count()).select_from(model)) or 0
    return schemas.SystemStats(
        users=count(models.User),
        mockups=count(models.Mockup),
        channels=count(models.Channel),
        profiles=count(models.Profile),
        experiments=count(models.Experiment),
        measurements=count(models.Measurement),
        open_alerts=db.scalar(
            select(func.count()).select_from(models.Alert).where(models.Alert.resolved_at.is_(None))
        )
        or 0,
    )


@router.get("/audit", response_model=list[schemas.AuditOut], summary="Audit Log")
def audit(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(admin_only)],
    limit: int = Query(default=50, ge=1, le=500),
) -> list[models.AuditLog]:
    return list(db.scalars(select(models.AuditLog).order_by(models.AuditLog.id.desc()).limit(limit)))
