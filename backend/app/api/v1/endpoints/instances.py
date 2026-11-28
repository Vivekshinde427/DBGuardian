"""Database instance CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import UserRole
from app.models.database_instance import DatabaseInstance
from app.schemas.database_instance import (
    DatabaseInstanceCreate,
    DatabaseInstanceUpdate,
    DatabaseInstanceOut,
)

router = APIRouter()


@router.get("/", response_model=List[DatabaseInstanceOut])
def list_instances(
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
):
    return db.query(DatabaseInstance).filter(DatabaseInstance.is_active == True).all()  # noqa: E712


@router.post("/", response_model=DatabaseInstanceOut, status_code=status.HTTP_201_CREATED)
def create_instance(
    instance_in: DatabaseInstanceCreate,
    db: Session = Depends(get_db),
    _: object = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    existing = db.query(DatabaseInstance).filter(
        DatabaseInstance.name == instance_in.name
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Instance with this name already exists")
    instance = DatabaseInstance(**instance_in.model_dump())
    db.add(instance)
    db.commit()
    db.refresh(instance)
    return instance


@router.get("/{instance_id}", response_model=DatabaseInstanceOut)
def get_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
):
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Instance not found")
    return instance


@router.patch("/{instance_id}", response_model=DatabaseInstanceOut)
def update_instance(
    instance_id: int,
    update_in: DatabaseInstanceUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Instance not found")
    for field, value in update_in.model_dump(exclude_none=True).items():
        setattr(instance, field, value)
    db.commit()
    db.refresh(instance)
    return instance


@router.delete("/{instance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(require_role(UserRole.admin)),
):
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Instance not found")
    instance.is_active = False
    db.commit()

