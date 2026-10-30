"""CRUD будівель."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.security import get_current_user
from app.services import admin as admin_service

router = APIRouter(prefix="/api/buildings", tags=["buildings"])
CurrentUser = Annotated[object, Depends(get_current_user)]


@router.get("", response_model=list[schemas.BuildingOut])
def list_buildings(db: Session = Depends(get_db), _: CurrentUser = None):
    return crud.list_buildings(db)


@router.post("", response_model=schemas.BuildingOut, status_code=201)
def create_building(
    payload: schemas.BuildingCreate, db: Session = Depends(get_db), user: CurrentUser = None
):
    building = crud.create_building(db, payload)
    admin_service.write_audit(db, user.id, "create", "building", building.id, building.name)
    return building


@router.get("/{building_id}", response_model=schemas.BuildingOut)
def get_building(building_id: int, db: Session = Depends(get_db), _: CurrentUser = None):
    building = crud.get_building(db, building_id)
    if building is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    return building


@router.patch("/{building_id}", response_model=schemas.BuildingOut)
def update_building(
    building_id: int,
    payload: schemas.BuildingUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = None,
):
    building = crud.get_building(db, building_id)
    if building is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    updated = crud.update_building(db, building, payload)
    admin_service.write_audit(db, user.id, "update", "building", building_id)
    return updated


@router.delete("/{building_id}", status_code=204)
def delete_building(building_id: int, db: Session = Depends(get_db), user: CurrentUser = None):
    building = crud.get_building(db, building_id)
    if building is None:
        raise HTTPException(status_code=404, detail="Будівлю не знайдено")
    crud.delete_building(db, building)
    admin_service.write_audit(db, user.id, "delete", "building", building_id)
    return Response(status_code=204)
