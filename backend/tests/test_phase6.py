"""
Backend tests: Phase 6 — Scheduled Jobs (APScheduler, Bounded Retries, and Incident Triggering).
"""

import pytest
import threading
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User, UserRole
from app.models.database_instance import DatabaseInstance
from app.models.health_check import HealthCheck, HealthStatus
from app.models.incident import Incident
from app.models.job_run import JobRun
from app.jobs.scheduler import (
    run_with_bounded_retry,
    execute_periodic_health_checks,
    execute_lab_maintenance_check,
    get_registered_jobs,
)


# --- Test DB Setup ---
TEST_SQLITE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_SQLITE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app, raise_server_exceptions=False)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db_session):
    user = User(
        username="admin_jobs",
        email="admin_jobs@test.local",
        hashed_password="hash",
        role=UserRole.admin,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def viewer_user(db_session):
    user = User(
        username="viewer_jobs",
        email="viewer_jobs@test.local",
        hashed_password="hash",
        role=UserRole.viewer,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def sample_instance(db_session):
    instance = DatabaseInstance(
        name="pg-sched-test",
        host="127.0.0.1",
        port=5432,
        db_name="dbguardian_lab",
        db_user="dbguardian_user",
        is_active=True,
    )
    db_session.add(instance)
    db_session.commit()
    db_session.refresh(instance)
    return instance


# --- 1. Scheduler Bounded Retry & Execution Tests ---

def test_run_with_bounded_retry_success(db_session):
    def successful_action(db):
        return "Everything normal."

    run_record = run_with_bounded_retry(
        job_name="test_success_job",
        action=successful_action,
        max_retries=2,
        db=db_session,
    )

    assert run_record.status == "succeeded"
    assert run_record.retry_count == 0
    assert run_record.details == "Everything normal."
    assert run_record.duration_ms is not None
    assert db_session.query(JobRun).count() == 1


def test_run_with_bounded_retry_failure(db_session):
    def failing_action(db):
        raise RuntimeError("Transient connection refused")

    run_record = run_with_bounded_retry(
        job_name="test_failing_job",
        action=failing_action,
        max_retries=2,
        db=db_session,
    )

    assert run_record.status == "failed"
    assert run_record.retry_count == 2
    assert "Transient connection refused" in run_record.error_message


def test_non_overlapping_lock_skips_concurrent_run(db_session):
    from app.jobs.scheduler import _job_locks

    job_name = "test_concurrent_job"
    lock = threading.Lock()
    _job_locks[job_name] = lock

    # Acquire lock manually to simulate an active running job
    lock.acquire()

    try:
        run_record = run_with_bounded_retry(
            job_name=job_name,
            action=lambda db: "done",
            db=db_session,
        )
        assert run_record.status == "skipped"
        assert "prior run still in progress" in run_record.details
    finally:
        lock.release()


# --- 2. Concrete Job Logic & Incident Integration ---

def test_periodic_health_checks_triggers_incident_on_failure(db_session, sample_instance):
    mock_health_check = HealthCheck(
        instance_id=sample_instance.id,
        status=HealthStatus.unavailable,
        error_message="Host unreachable (Connection refused)",
    )

    with patch("app.jobs.scheduler.run_health_check", return_value=mock_health_check):
        summary = execute_periodic_health_checks(db_session)

    assert "1 unavailable" in summary

    # Verify that an incident ticket was automatically created by the scheduled job
    incidents = db_session.query(Incident).all()
    assert len(incidents) == 1
    assert incidents[0].source == "scheduled_job"
    assert incidents[0].instance_id == sample_instance.id
    assert "Host unreachable" in incidents[0].description


def test_lab_maintenance_check(db_session, sample_instance):
    summary = execute_lab_maintenance_check(db_session)
    assert "Lab maintenance completed" in summary


# --- 3. API Endpoints Integration Tests ---

def test_jobs_list_api(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.get("/api/v1/jobs/")
    assert res.status_code == 200
    jobs = res.json()
    assert len(jobs) >= 2
    job_ids = [j["id"] for j in jobs]
    assert "periodic_health_checks" in job_ids


def test_job_history_api(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    db_session.add(JobRun(
        job_name="periodic_health_checks",
        status="succeeded",
        duration_ms=15.2,
        retry_count=0,
        details="Checked 1 instance: 1 healthy.",
    ))
    db_session.commit()

    res = client.get("/api/v1/jobs/history")
    assert res.status_code == 200
    runs = res.json()
    assert len(runs) == 1
    assert runs[0]["job_name"] == "periodic_health_checks"


def test_trigger_job_viewer_forbidden(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.post("/api/v1/jobs/periodic_health_checks/trigger")
    assert res.status_code == 403


def test_trigger_job_admin_success(client, db_session, admin_user):
    app.dependency_overrides[get_current_user] = lambda: admin_user
    res = client.post("/api/v1/jobs/periodic_health_checks/trigger")
    assert res.status_code == 200
    assert res.json()["status"] == "triggered"
