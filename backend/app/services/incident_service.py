"""
Incident Management & Log Analysis Service.
Handles:
1. Incident creation with automated deduplication on open issues.
2. SLA deadline assignment and status lifecycle (Open -> Investigating -> Resolved).
3. Audit logging for compliance and tracking.
4. Log ingestion with automated secret redaction and error pattern classification.
"""

import re
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.models.audit_log import AuditLog
from app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate,
    IncidentOut,
    IncidentSummary,
    LogEntry,
    LogAnalysisResponse,
)

# Default SLA deadlines in hours
DEFAULT_SLA_HOURS = {
    IncidentSeverity.critical: 1,
    IncidentSeverity.high: 4,
    IncidentSeverity.medium: 24,
    IncidentSeverity.low: 72,
}

# Regex patterns for sensitive credential redaction
SECRET_PATTERNS = [
    (re.compile(r"(?i)(password\s*[:=]\s*)([^\s,;'\"&]+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(token\s*[:=]\s*)([^\s,;'\"&]+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(secret\s*[:=]\s*)([^\s,;'\"&]+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(key\s*[:=]\s*)([^\s,;'\"&]+)"), r"\1[REDACTED]"),
    (re.compile(r"postgresql(?:\+psycopg)?://([^:]+):([^@]+)@"), r"postgresql://\1:[REDACTED]@"),
]


def redact_secrets(text: str) -> Tuple[str, bool]:
    """Scrub sensitive credentials from log text."""
    redacted = False
    cleaned = text
    for pattern, replacement in SECRET_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(replacement, cleaned)
            redacted = True
    return cleaned, redacted


def create_or_deduplicate_incident(
    db: Session,
    data: IncidentCreate,
    dedup_key: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Incident:
    """
    Creates a new incident, or deduplicates against existing active (open/investigating)
    incidents with the same dedup_key.
    """
    if dedup_key:
        existing = (
            db.query(Incident)
            .filter(
                Incident.dedup_key == dedup_key,
                Incident.status.in_([IncidentStatus.open, IncidentStatus.investigating]),
            )
            .first()
        )
        if existing:
            # Update description and timestamp without creating a duplicate incident ticket
            existing.description = f"{existing.description}\n---\n[Repeated occurrence at {datetime.now(timezone.utc).isoformat()}]: {data.description}"
            db.commit()
            db.refresh(existing)
            return existing

    # Calculate SLA Deadline
    hours = data.sla_hours or DEFAULT_SLA_HOURS.get(data.severity, 24)
    deadline = datetime.now(timezone.utc) + timedelta(hours=hours)

    incident = Incident(
        title=data.title,
        description=data.description,
        severity=data.severity,
        status=IncidentStatus.open,
        source=data.source,
        instance_id=data.instance_id,
        assigned_to_id=data.assigned_to_id,
        dedup_key=dedup_key,
        sla_deadline=deadline,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    # Record Audit Log
    audit = AuditLog(
        user_id=user_id,
        action="INCIDENT_CREATED",
        target_type="incident",
        target_id=incident.id,
        details=f"Created incident '{incident.title}' with severity {incident.severity.value}",
    )
    db.add(audit)
    db.commit()

    return incident


def update_incident(
    db: Session,
    incident_id: int,
    update_data: IncidentUpdate,
    user_id: Optional[int] = None,
) -> Incident:
    """Update incident status, assignment, or resolution notes."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise ValueError("Incident not found")

    old_status = incident.status
    for field, value in update_data.model_dump(exclude_none=True).items():
        setattr(incident, field, value)

    # Handle resolution transition
    if update_data.status == IncidentStatus.resolved and old_status != IncidentStatus.resolved:
        incident.resolved_at = datetime.now(timezone.utc)
    elif update_data.status and update_data.status != IncidentStatus.resolved:
        incident.resolved_at = None

    db.commit()
    db.refresh(incident)

    # Record audit log
    audit = AuditLog(
        user_id=user_id,
        action="INCIDENT_UPDATED",
        target_type="incident",
        target_id=incident.id,
        details=f"Status changed from {old_status.value} to {incident.status.value}",
    )
    db.add(audit)
    db.commit()

    return incident


def _make_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_incidents_summary(db: Session) -> IncidentSummary:
    """Calculate summary metrics for the operational incidents dashboard."""
    now = datetime.now(timezone.utc)
    all_incidents = db.query(Incident).all()

    total_open = sum(1 for i in all_incidents if i.status == IncidentStatus.open)
    total_investigating = sum(1 for i in all_incidents if i.status == IncidentStatus.investigating)
    total_resolved = sum(1 for i in all_incidents if i.status == IncidentStatus.resolved)
    critical_open = sum(
        1 for i in all_incidents if i.severity == IncidentSeverity.critical and i.status != IncidentStatus.resolved
    )
    sla_breached = sum(
        1 for i in all_incidents if i.status != IncidentStatus.resolved and i.sla_deadline and _make_aware(i.sla_deadline) < now
    )

    return IncidentSummary(
        total_open=total_open,
        total_investigating=total_investigating,
        total_resolved=total_resolved,
        critical_open=critical_open,
        sla_breached_count=sla_breached,
    )


def analyze_sample_logs(source_name: str = "postgresql-main.log", custom_lines: Optional[List[str]] = None) -> LogAnalysisResponse:
    """
    Ingest, parse, and redact log lines for inspection.
    Detects error levels and scrubs credentials cleanly.
    """
    # Realistic operational database log lines for demonstration
    default_lines = [
        "2026-11-28 20:00:01.120 UTC [1402] LOG: database system was shut down at 2026-11-28 19:59:45 UTC",
        "2026-11-28 20:00:01.145 UTC [1401] LOG: database system is ready to accept connections",
        "2026-11-28 20:15:32.410 UTC [1822] ERROR: connection to client lost while executing query",
        "2026-11-28 20:20:11.890 UTC [1940] WARNING: terminating connection due to administrator command",
        "2026-11-28 20:25:00.005 UTC [2011] ERROR: password authentication failed for user 'analyst' with password=SuperSecretPassword123!",
        "2026-11-28 20:30:15.650 UTC [2104] WARNING: checkpoints are occurring too frequently (9 seconds apart)",
        "2026-11-28 20:35:44.200 UTC [2280] ERROR: canceling statement due to statement timeout (5000ms exceeded)",
        "2026-11-28 20:40:02.100 UTC [2410] LOG: autovacuum: processing database 'dbguardian_lab'",
    ]

    raw_lines = custom_lines if custom_lines is not None else default_lines
    entries: List[LogEntry] = []
    error_count = 0
    warn_count = 0

    for line in raw_lines:
        redacted_text, was_redacted = redact_secrets(line)
        level = "INFO"
        if "ERROR:" in redacted_text or "FATAL:" in redacted_text or "PANIC:" in redacted_text:
            level = "ERROR"
            error_count += 1
        elif "WARNING:" in redacted_text:
            level = "WARN"
            warn_count += 1
        elif "DEBUG:" in redacted_text:
            level = "DEBUG"

        timestamp_match = re.match(r"^(\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}(?:\.\d+)?)", redacted_text)
        ts = timestamp_match.group(1) if timestamp_match else datetime.now(timezone.utc).isoformat()

        entries.append(
            LogEntry(
                timestamp=ts,
                level=level,
                source=source_name,
                message=redacted_text,
                redacted=was_redacted,
            )
        )

    summary = (
        f"Analyzed {len(entries)} lines from '{source_name}': {error_count} errors, {warn_count} warnings detected. "
        f"Automated credential scrubbing sanitized sensitive authentication strings."
    )

    return LogAnalysisResponse(
        source=source_name,
        total_lines=len(entries),
        error_count=error_count,
        warn_count=warn_count,
        entries=entries,
        summary=summary,
    )
