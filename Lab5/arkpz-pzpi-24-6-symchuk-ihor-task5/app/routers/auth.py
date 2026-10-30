"""Автентифікація та профіль користувача."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/token", response_model=schemas.Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = crud.get_user_by_email(db, str(payload.email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Невірна пошта або пароль")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Обліковий запис заблоковано")
    return schemas.Token(access_token=create_access_token(user.email, user.role))


@router.get("/me", response_model=schemas.UserOut)
def me(user=Depends(get_current_user)):
    return user
