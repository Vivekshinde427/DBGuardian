"""Pydantic schemas for DatabaseInstance."""

from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional


class DatabaseInstanceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    host: str = Field(..., min_length=1)
    port: int = Field(5432, ge=1, le=65535)
    db_name: str = Field(..., min_length=1)
    db_user: str = Field(..., min_length=1)
    description: Optional[str] = None


class DatabaseInstanceUpdate(BaseModel):
    name: Optional[str] = None
    host: Optional[str] = None
    port: Optional[int] = Field(None, ge=1, le=65535)
    db_name: Optional[str] = None
    db_user: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class DatabaseInstanceOut(BaseModel):
    id: int
    name: str
    host: str
    port: int
    db_name: str
    db_user: str
    description: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}

