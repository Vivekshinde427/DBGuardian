"""Pydantic schemas for Database Backup & Recovery."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class BackupCreateRequest(BaseModel):
    instance_id: int
    backup_name: Optional[str] = Field(None, max_length=128)


class BackupOut(BaseModel):
    id: int
    instance_id: int
    backup_name: str
    file_path: str
    file_size_bytes: Optional[int] = None
    status: str
    verification_status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    verification_details: Optional[str] = None

    model_config = {"from_attributes": True}


class RestoreVerifyResponse(BaseModel):
    backup_id: int
    verification_status: str
    verified_at: datetime
    artifact_size_bytes: int
    disposable_target_db: str
    message: str
    details: Optional[str] = None
