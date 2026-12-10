from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/token", response_model=schemas.Token, summary="Login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
) -> schemas.Token:
    user = crud.get_user_by_email(db, form.username)
    if user is None or not user.is_active or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Невірна електронна пошта або пароль")
    return schemas.Token(access_token=create_access_token(user.email, user.role))


@router.get("/me", response_model=schemas.UserOut, summary="Me")
def me(user: Annotated[schemas.UserOut, Depends(get_current_user)]) -> schemas.UserOut:
    return user
