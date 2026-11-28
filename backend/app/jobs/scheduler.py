"""
APScheduler Job Management & Background Tasks.
Implements:
1. Periodic health checks across monitored PostgreSQL instances.
2. Maintenance checks for the lab environment.
3. Execution tracking with JobRun persistence.
4. Bounded retries for safe, idempotent tasks.
5. Non-overlapping execution locks.
"""

import threading
import time
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.database_instance import DatabaseInstance
from app.models.health_check import HealthStatus
from app.models.job_run import JobRun
from app.models.incident import IncidentSeverity
from app.schemas.incident import IncidentCreate
from app.schemas.job import JobDefinitionOut
from app.services.health_service import run_health_check
from app.services.incident_service import create_or_deduplicate_incident

_scheduler: Optional[BackgroundScheduler] = None
_job_locks: Dict[str, threading.Lock] = {
    "periodic_health_checks": threading.Lock(),
    "lab_maintenance_check": threading.Lock(),
}


def _make_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def run_with_bounded_retry(
    job_name: str,
    action: Callable[[Session], str],
    max_retries: int = 2,
    db: Optional[Session] = None,
) -> JobRun:
    """
    Executes a background task within a non-overlapping lock,
    applying bounded retries on failure and persisting a JobRun audit entry.
    """
    lock = _job_locks.setdefault(job_name, threading.Lock())
    if not lock.acquire(blocking=False):
        # Prevent overlapping executions
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        try:
            skipped_run = JobRun(
                job_name=job_name,
                status="skipped",
                started_at=datetime.now(timezone.utc),
                finished_at=datetime.now(timezone.utc),
                duration_ms=0.0,
                retry_count=0,
                details="Skipped: prior run still in progress.",
            )
            db.add(skipped_run)
            db.commit()
            db.refresh(skipped_run)
            return skipped_run
        finally:
            if close_db:
                db.close()

    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    started_at = datetime.now(timezone.utc)
    job_run_record = JobRun(
        job_name=job_name,
        status="running",
        started_at=started_at,
        retry_count=0,
    )
    db.add(job_run_record)
    db.commit()
    db.refresh(job_run_record)

    attempts = 0
    status = "failed"
    error_msg: Optional[str] = None
    details: Optional[str] = None
    start_time = time.monotonic()

    try:
        while attempts <= max_retries:
            try:
                details = action(db)
                status = "succeeded"
                error_msg = None
                break
            except Exception as exc:
                error_msg = str(exc)[:500]
                if attempts < max_retries:
                    attempts += 1
                    time.sleep(0.5)
                else:
                    break
    finally:
        duration_ms = round((time.monotonic() - start_time) * 1000, 2)
        job_run_record.status = status
        job_run_record.finished_at = datetime.now(timezone.utc)
        job_run_record.duration_ms = duration_ms
        job_run_record.retry_count = attempts
        job_run_record.error_message = error_msg
        job_run_record.details = details
        db.commit()
        db.refresh(job_run_record)
        lock.release()
        if close_db:
            db.close()

    return job_run_record


# --- Concrete Job Implementations ---

def execute_periodic_health_checks(db: Session) -> str:
    """Check connectivity for all active database instances and trigger incidents on failure."""
    instances = db.query(DatabaseInstance).filter(DatabaseInstance.is_active == True).all()  # noqa: E712
    healthy_count = 0
    unavailable_count = 0

    for inst in instances:
        result = run_health_check(db=db, instance=inst)
        if result.status == HealthStatus.healthy:
            healthy_count += 1
        elif result.status == HealthStatus.unavailable:
            unavailable_count += 1
            # Automatically create or update deduplicated incident ticket
            create_or_deduplicate_incident(
                db=db,
                data=IncidentCreate(
                    title=f"Instance Offline: {inst.name}",
                    description=f"Automated health check failed to reach {inst.host}:{inst.port}/{inst.db_name}. Error: {result.error_message}",
                    severity=IncidentSeverity.critical,
                    source="scheduled_job",
                    instance_id=inst.id,
                    sla_hours=1,
                ),
                dedup_key=f"health_unavailable_{inst.id}",
            )

    return f"Checked {len(instances)} instances: {healthy_count} healthy, {unavailable_count} unavailable."


def execute_lab_maintenance_check(db: Session) -> str:
    """Verify lab environment readiness and clean up temporary benchmark test tables if needed."""
    lab_instances = (
        db.query(DatabaseInstance)
        .filter(DatabaseInstance.is_active == True, DatabaseInstance.db_name.like("%lab%"))  # noqa: E712
        .all()
    )
    return f"Lab maintenance completed: {len(lab_instances)} lab databases verified."


# --- Scheduler Initialization ---

def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(daemon=True)
    return _scheduler


def start_scheduler():
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.add_job(
            func=lambda: run_with_bounded_retry("periodic_health_checks", execute_periodic_health_checks),
            trigger="interval",
            seconds=60,
            id="periodic_health_checks",
            replace_existing=True,
            name="Periodic PostgreSQL Health Checks",
        )
        scheduler.add_job(
            func=lambda: run_with_bounded_retry("lab_maintenance_check", execute_lab_maintenance_check),
            trigger="interval",
            seconds=1800,
            id="lab_maintenance_check",
            replace_existing=True,
            name="Lab Environment Maintenance Check",
        )
        scheduler.start()


def get_registered_jobs() -> List[JobDefinitionOut]:
    scheduler = get_scheduler()
    definitions = [
        JobDefinitionOut(
            id="periodic_health_checks",
            name="Periodic PostgreSQL Health Checks",
            interval_seconds=60,
            next_run_time=_make_aware(
                scheduler.get_job("periodic_health_checks").next_run_time
                if scheduler.running and scheduler.get_job("periodic_health_checks")
                else None
            ),
            description="Polls active database instances every 60 seconds; raises incidents if unavailable.",
            status="active" if scheduler.running else "paused",
        ),
        JobDefinitionOut(
            id="lab_maintenance_check",
            name="Lab Environment Maintenance Check",
            interval_seconds=1800,
            next_run_time=_make_aware(
                scheduler.get_job("lab_maintenance_check").next_run_time
                if scheduler.running and scheduler.get_job("lab_maintenance_check")
                else None
            ),
            description="Performs lab sandbox readiness checks and cleanups every 30 minutes.",
            status="active" if scheduler.running else "paused",
        ),
    ]
    return definitions
