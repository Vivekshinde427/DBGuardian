"""Health check endpoints."""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import UserRole
from app.models.database_instance import DatabaseInstance
from app.schemas.health_check import HealthCheckOut, HealthCheckSummary
from app.services.health_service import run_health_check, get_health_summary

router = APIRouter()


@router.post("/{instance_id}/check", response_model=HealthCheckOut)
def trigger_health_check(
    instance_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """Manually trigger a health check for a database instance."""
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Instance not found")
    return run_health_check(db=db, instance=instance)


@router.get("/{instance_id}/history", response_model=List[HealthCheckOut])
def get_check_history(
    instance_id: int,
    limit: int = 50,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
):
    """Return the last N health check records for an instance."""
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Instance not found")
    from app.models.health_check import HealthCheck
    return (
        db.query(HealthCheck)
        .filter(HealthCheck.instance_id == instance_id)
        .order_by(HealthCheck.checked_at.desc())
        .limit(min(limit, 200))
        .all()
    )


@router.get("/summary", response_model=List[HealthCheckSummary])
def health_summary(
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
):
    """Return latest status and 24h uptime for all active instances."""
    return get_health_summary(db)

