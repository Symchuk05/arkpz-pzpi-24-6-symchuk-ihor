"""Адміністративні ендпоінти."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.security import require_roles
from app.services import admin as admin_service

router = APIRouter(prefix="/api/admin", tags=["admin"])
AdminUser = Annotated[object, Depends(require_roles("admin"))]


@router.get("/stats", response_model=schemas.SystemStats)
def stats(db: Session = Depends(get_db), _: AdminUser = None):
    return admin_service.system_stats(db)


@router.get("/audit", response_model=list[schemas.AuditOut])
def audit(limit: int = 100, db: Session = Depends(get_db), _: AdminUser = None):
    return admin_service.list_audit(db, limit)


@router.get("/settings", response_model=list[schemas.SettingOut])
def settings(db: Session = Depends(get_db), _: AdminUser = None):
    return admin_service.list_settings(db)


@router.put("/settings/{key}", response_model=schemas.SettingOut)
def set_setting(
    key: str, payload: schemas.SettingUpdate, db: Session = Depends(get_db), user: AdminUser = None
):
    item = admin_service.set_setting(db, key, payload.value)
    admin_service.write_audit(db, user.id, "update", "setting", None, f"{key}={payload.value}")
    return item
