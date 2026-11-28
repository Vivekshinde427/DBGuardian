"""Pydantic schemas for SQL Performance Analyzer."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ExplainRequest(BaseModel):
    instance_id: int
    sql: str = Field(..., min_length=1, max_length=10000, description="Read-only SELECT query to analyze")
    analyze: bool = Field(False, description="Whether to run EXPLAIN ANALYZE (executes the query)")


class ExplainResponse(BaseModel):
    plan_format: str = "json"
    raw_plan: List[Dict[str, Any]]
    summary: str
    total_cost: Optional[float] = None
    execution_time_ms: Optional[float] = None
    planning_time_ms: Optional[float] = None
    scan_types: List[str] = Field(default_factory=list)
    has_seq_scan: bool = False
    recommendations: List[str] = Field(default_factory=list)


class IndexExperimentRequest(BaseModel):
    instance_id: int
    table_name: str = Field(..., min_length=1)
    column_name: str = Field(..., min_length=1)
    query_sql: str = Field(..., min_length=1, max_length=10000)


class IndexExperimentResult(BaseModel):
    scan_type: str
    execution_time_ms: float
    total_cost: float
    plan_summary: str


class IndexExperimentResponse(BaseModel):
    table_name: str
    column_name: str
    before_index: IndexExperimentResult
    after_index: IndexExperimentResult
    speedup_factor: Optional[float] = None
    recommendation: str
    tradeoffs_note: str


class SeedDataRequest(BaseModel):
    instance_id: int
    row_count: int = Field(10000, ge=100, le=100000)


class SeedDataResponse(BaseModel):
    table_name: str
    rows_inserted: int
    status: str
    message: str
