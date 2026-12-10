from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/api/users", tags=["users"])
admin_only = require_roles("admin")


@router.get("", response_model=list[schemas.UserOut], summary="List Users")
def list_users(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> list[models.User]:
    return list(db.scalars(select(models.User).order_by(models.User.id)))


@router.post("", response_model=schemas.UserOut, status_code=201, summary="Create User")
def create_user(
    payload: schemas.UserCreate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(admin_only)],
) -> models.User:
    if crud.get_user_by_email(db, str(payload.email)):
        raise HTTPException(status_code=409, detail="Користувач з такою поштою вже існує")
    user = crud.create_user(db, payload)
    crud.audit(db, actor, "create", "user", user.id, f"роль: {user.role}")
    db.commit()
    return user


@router.patch("/{user_id}", response_model=schemas.UserOut, summary="Update User")
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(admin_only)],
) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Користувача не знайдено")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    crud.audit(db, actor, "update", "user", user.id, str(payload.model_dump(exclude_unset=True)))
    db.commit()
    db.refresh(user)
    return user
