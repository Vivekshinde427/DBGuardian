"""Log Analysis API endpoints."""

from fastapi import APIRouter, Depends
from typing import Optional

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.incident import LogAnalysisResponse
from app.services.incident_service import analyze_sample_logs

router = APIRouter()


@router.get("/analyze", response_model=LogAnalysisResponse)
def analyze_logs(
    source: str = "postgresql-main.log",
    _: User = Depends(get_current_user),
):
    """
    Ingest, parse, and redact log lines for inspection.
    Scrubs passwords and API keys, classifies severity, and highlights operational errors.
    """
    return analyze_sample_logs(source_name=source)
