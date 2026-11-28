"""Pydantic schemas for Scheduled Jobs and Background Tasks."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class JobDefinitionOut(BaseModel):
    id: str
    name: str
    interval_seconds: int
    next_run_time: Optional[datetime] = None
    description: str
    status: str = "active"


class JobRunOut(BaseModel):
    id: int
    job_name: str
    status: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    retry_count: int
    error_message: Optional[str] = None
    details: Optional[str] = None

    model_config = {"from_attributes": True}


class JobTriggerResponse(BaseModel):
    job_name: str
    status: str
    message: str
