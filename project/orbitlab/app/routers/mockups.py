from __future__ import annotations

import io
import json
from typing import Annotated

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/api/mockups", tags=["mockups"])
engineer = require_roles("admin", "analyst")


@router.get("", response_model=list[schemas.MockupOut], summary="List Mockups")
def list_mockups(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> list[models.Mockup]:
    return crud.list_mockups(db)


@router.post("", response_model=schemas.MockupOut, status_code=201, summary="Create Mockup")
def create_mockup(
    payload: schemas.MockupCreate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Mockup:
    mockup = crud.create_mockup(db, payload)
    crud.audit(db, actor, "create", "mockup", mockup.id, mockup.name)
    db.commit()
    return mockup


@router.get("/{mockup_id}", response_model=schemas.MockupOut, summary="Get Mockup")
def get_mockup(
    mockup_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> models.Mockup:
    mockup = crud.get_mockup(db, mockup_id)
    if mockup is None:
        raise HTTPException(status_code=404, detail="Макет не знайдено")
    return mockup


@router.get(
    "/{mockup_id}/qr.png",
    summary="Mockup QR Code",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}, "description": "PNG з QR-кодом макета"}},
)
def mockup_qr(
    mockup_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> Response:
    """QR для Android-клієнта: містить id і серійний номер макета."""
    mockup = crud.get_mockup(db, mockup_id)
    if mockup is None:
        raise HTTPException(status_code=404, detail="Макет не знайдено")
    payload = json.dumps(
        {"mockup_id": mockup.id, "serial_number": mockup.serial_number},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    image = qrcode.make(payload)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="mockup-{mockup.id}-qr.png"'},
    )


@router.get("/{mockup_id}/channels", response_model=list[schemas.ChannelOut], summary="List Channels")
def list_channels(
    mockup_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[models.User, Depends(get_current_user)],
) -> list[models.Channel]:
    if crud.get_mockup(db, mockup_id) is None:
        raise HTTPException(status_code=404, detail="Макет не знайдено")
    return crud.list_channels(db, mockup_id)


@router.post("/{mockup_id}/channels", response_model=schemas.ChannelOut, status_code=201, summary="Add Channel")
def add_channel(
    mockup_id: int,
    payload: schemas.ChannelCreate,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[models.User, Depends(engineer)],
) -> models.Channel:
    mockup = crud.get_mockup(db, mockup_id)
    if mockup is None:
        raise HTTPException(status_code=404, detail="Макет не знайдено")
    channel = crud.add_channel(db, mockup, payload)
    crud.audit(db, actor, "create", "channel", channel.id, f"{channel.code} ({channel.kind})")
    db.commit()
    return channel
