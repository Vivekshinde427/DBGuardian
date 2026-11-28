"""Scheduled Jobs API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.job_run import JobRun
from app.schemas.job import JobDefinitionOut, JobRunOut, JobTriggerResponse
from app.jobs.scheduler import (
    get_registered_jobs,
    run_with_bounded_retry,
    execute_periodic_health_checks,
    execute_lab_maintenance_check,
)

router = APIRouter()

JOB_ACTION_MAP = {
    "periodic_health_checks": execute_periodic_health_checks,
    "lab_maintenance_check": execute_lab_maintenance_check,
}


@router.get("/", response_model=List[JobDefinitionOut])
def list_jobs(
    _: User = Depends(get_current_user),
):
    """List registered scheduled background jobs and next execution timestamps."""
    return get_registered_jobs()


@router.get("/history", response_model=List[JobRunOut])
def list_job_runs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Retrieve historical background job execution records."""
    return db.query(JobRun).order_by(JobRun.started_at.desc()).limit(min(limit, 200)).all()


@router.post("/{job_name}/trigger", response_model=JobTriggerResponse)
def trigger_job(
    job_name: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """Manually trigger immediate execution of a scheduled job in the background."""
    if job_name not in JOB_ACTION_MAP:
        raise HTTPException(status_code=404, detail=f"Job '{job_name}' is not registered.")

    action_fn = JOB_ACTION_MAP[job_name]

    # Execute in background task so API responds immediately
    background_tasks.add_task(run_with_bounded_retry, job_name, action_fn)

    return JobTriggerResponse(
        job_name=job_name,
        status="triggered",
        message=f"Job '{job_name}' dispatched for background execution.",
    )
