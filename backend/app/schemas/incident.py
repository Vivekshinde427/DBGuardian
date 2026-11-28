"""Pydantic schemas for Incident Management."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models.incident import IncidentSeverity, IncidentStatus


class IncidentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    severity: IncidentSeverity = IncidentSeverity.medium
    source: str = Field("manual", max_length=64)
    instance_id: Optional[int] = None
    assigned_to_id: Optional[int] = None
    sla_hours: Optional[int] = Field(None, ge=1, le=720)


class IncidentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[IncidentSeverity] = None
    status: Optional[IncidentStatus] = None
    assigned_to_id: Optional[int] = None
    resolution_notes: Optional[str] = None


class IncidentOut(BaseModel):
    id: int
    title: str
    description: str
    severity: IncidentSeverity
    status: IncidentStatus
    source: str
    instance_id: Optional[int]
    assigned_to_id: Optional[int]
    dedup_key: Optional[str]
    resolution_notes: Optional[str]
    sla_deadline: Optional[datetime]
    created_at: datetime
    resolved_at: Optional[datetime]
    is_sla_breached: bool = False

    model_config = {"from_attributes": True}


class IncidentSummary(BaseModel):
    total_open: int
    total_investigating: int
    total_resolved: int
    critical_open: int
    sla_breached_count: int


class LogEntry(BaseModel):
    timestamp: str
    level: str  # ERROR, WARN, INFO, DEBUG
    source: str
    message: str
    redacted: bool = False


class LogAnalysisResponse(BaseModel):
    source: str
    total_lines: int
    error_count: int
    warn_count: int
    entries: list[LogEntry]
    summary: str
