"""Pydantic schemas for HealthCheck."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.health_check import HealthStatus


class HealthCheckOut(BaseModel):
    id: int
    instance_id: int
    checked_at: datetime
    status: HealthStatus
    response_time_ms: Optional[float]
    error_message: Optional[str]
    db_version: Optional[str]
    active_connections: Optional[int]
    max_connections: Optional[int]

    model_config = {"from_attributes": True}


class HealthCheckSummary(BaseModel):
    """Latest status summary for a database instance."""
    instance_id: int
    instance_name: str
    latest_status: Optional[HealthStatus]
    latest_checked_at: Optional[datetime]
    latest_response_time_ms: Optional[float]
    uptime_pct_24h: Optional[float]  # percentage of healthy checks in last 24h

