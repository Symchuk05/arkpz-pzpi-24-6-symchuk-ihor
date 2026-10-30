"""Управління користувачами (тільки адміністратор)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import require_roles
from app.services import admin as admin_service

router = APIRouter(prefix="/api/users", tags=["users"])
AdminUser = Annotated[object, Depends(require_roles("admin"))]


@router.get("", response_model=list[schemas.UserOut])
def list_users(db: Session = Depends(get_db), _: AdminUser = None):
    return crud.list_users(db)


@router.post("", response_model=schemas.UserOut, status_code=201)
def create_user(payload: schemas.UserCreate, db: Session = Depends(get_db), user: AdminUser = None):
    if crud.get_user_by_email(db, str(payload.email)):
        raise HTTPException(status_code=409, detail="Користувач з такою поштою вже існує")
    created = crud.create_user(db, payload)
    admin_service.write_audit(db, user.id, "create", "user", created.id, created.email)
    return created


@router.patch("/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    db: Session = Depends(get_db),
    user: AdminUser = None,
):
    target = db.get(type(user), user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Користувача не знайдено")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(target, field, value)
    db.commit()
    db.refresh(target)
    admin_service.write_audit(db, user.id, "update", "user", target.id)
    return target
