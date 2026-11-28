"""Pydantic schemas for SQL Workbench."""

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class QueryExecuteRequest(BaseModel):
    instance_id: int
    sql: str = Field(..., min_length=1, max_length=10000, description="Read-only SELECT statement")
    row_limit: Optional[int] = Field(100, ge=1, le=1000, description="Maximum rows to return")


class QueryExecuteResponse(BaseModel):
    columns: List[str]
    rows: List[List[Any]]
    row_count: int
    duration_ms: float
    truncated: bool = False
    message: Optional[str] = None


class QueryHistoryOut(BaseModel):
    id: int
    instance_id: int
    query_text: str
    status: str
    duration_ms: float
    row_count: Optional[int]
    error_message: Optional[str]
    executed_at: datetime

    model_config = {"from_attributes": True}


class TableColumnInfo(BaseModel):
    column_name: str
    data_type: str
    is_nullable: bool


class TableInfo(BaseModel):
    table_name: str
    columns: List[TableColumnInfo]
