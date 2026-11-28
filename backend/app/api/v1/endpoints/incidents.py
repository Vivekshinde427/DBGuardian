"""Incident Management API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timezone

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.incident import Incident, IncidentStatus, IncidentSeverity
from app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate,
    IncidentOut,
    IncidentSummary,
)
from app.services.incident_service import (
    create_or_deduplicate_incident,
    update_incident,
    get_incidents_summary,
)

router = APIRouter()


def _make_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.get("/", response_model=List[IncidentOut])
def list_incidents(
    status_filter: Optional[IncidentStatus] = None,
    severity_filter: Optional[IncidentSeverity] = None,
    instance_id: Optional[int] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List operational incidents with optional filtering."""
    query = db.query(Incident)
    if status_filter:
        query = query.filter(Incident.status == status_filter)
    if severity_filter:
        query = query.filter(Incident.severity == severity_filter)
    if instance_id:
        query = query.filter(Incident.instance_id == instance_id)

    incidents = query.order_by(Incident.created_at.desc()).limit(min(limit, 200)).all()
    now = datetime.now(timezone.utc)

    # Attach computed SLA breach flag
    results = []
    for inc in incidents:
        out = IncidentOut.model_validate(inc)
        out.is_sla_breached = bool(
            inc.status != IncidentStatus.resolved
            and inc.sla_deadline
            and _make_aware(inc.sla_deadline) < now
        )
        results.append(out)

    return results


@router.get("/summary", response_model=IncidentSummary)
def incidents_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return overall operational incident metrics."""
    return get_incidents_summary(db)


@router.post("/", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    data: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """Manually report an operational incident or alert."""
    incident = create_or_deduplicate_incident(
        db=db,
        data=data,
        dedup_key=f"manual_{data.instance_id}_{data.title[:20]}" if data.instance_id else None,
        user_id=current_user.id,
    )
    return incident


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Fetch details of a single incident."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    out = IncidentOut.model_validate(incident)
    now = datetime.now(timezone.utc)
    out.is_sla_breached = bool(
        incident.status != IncidentStatus.resolved
        and incident.sla_deadline
        and _make_aware(incident.sla_deadline) < now
    )
    return out


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident_details(
    incident_id: int,
    update_data: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """Update incident status, assign owner, or resolve with resolution notes."""
    try:
        updated = update_incident(
            db=db,
            incident_id=incident_id,
            update_data=update_data,
            user_id=current_user.id,
        )
        return updated
    except ValueError:
        raise HTTPException(status_code=404, detail="Incident not found")
