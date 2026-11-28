"""Pydantic schemas for Audit Logs."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int]
    action: str
    target_type: str
    target_id: Optional[int]
    details: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
