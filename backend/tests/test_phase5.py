"""
Backend tests: Phase 5 — Incidents Management, Deduplication, Audit Trail, and Log Redaction.
"""

import pytest
from datetime import datetime, timezone, timedelta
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
from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.models.audit_log import AuditLog
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.services.incident_service import (
    create_or_deduplicate_incident,
    update_incident,
    redact_secrets,
    analyze_sample_logs,
    get_incidents_summary,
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
        username="admin_ops",
        email="admin_ops@test.local",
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
        username="viewer_ops",
        email="viewer_ops@test.local",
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
        name="pg-incident-node",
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


# --- 1. Incident Creation & Deduplication Unit Tests ---

def test_create_incident_sets_sla_and_audit(db_session, admin_user, sample_instance):
    data = IncidentCreate(
        title="High Memory Usage",
        description="RAM consumption above 90%",
        severity=IncidentSeverity.high,
        instance_id=sample_instance.id,
    )
    incident = create_or_deduplicate_incident(
        db=db_session,
        data=data,
        dedup_key="inst_mem_high",
        user_id=admin_user.id,
    )

    assert incident.id is not None
    assert incident.status == IncidentStatus.open
    assert incident.sla_deadline is not None
    # High severity default SLA is 4 hours
    deadline = (
        incident.sla_deadline.replace(tzinfo=timezone.utc)
        if incident.sla_deadline.tzinfo is None
        else incident.sla_deadline
    )
    assert deadline > datetime.now(timezone.utc)

    # Verify audit log was created
    audit = db_session.query(AuditLog).filter(AuditLog.target_id == incident.id).first()
    assert audit is not None
    assert audit.action == "INCIDENT_CREATED"


def test_deduplication_updates_existing_open_incident(db_session, admin_user, sample_instance):
    data1 = IncidentCreate(
        title="Connection Failure",
        description="First attempt timeout",
        severity=IncidentSeverity.critical,
        instance_id=sample_instance.id,
    )
    inc1 = create_or_deduplicate_incident(
        db=db_session, data=data1, dedup_key="conn_timeout_inst1", user_id=admin_user.id
    )

    # Trigger second failure with the same dedup_key
    data2 = IncidentCreate(
        title="Connection Failure",
        description="Second attempt timeout",
        severity=IncidentSeverity.critical,
        instance_id=sample_instance.id,
    )
    inc2 = create_or_deduplicate_incident(
        db=db_session, data=data2, dedup_key="conn_timeout_inst1", user_id=admin_user.id
    )

    # Should be the same incident ID without creating duplicates
    assert inc1.id == inc2.id
    assert db_session.query(Incident).count() == 1
    assert "Repeated occurrence" in inc2.description


def test_incident_lifecycle_resolution(db_session, admin_user, sample_instance):
    data = IncidentCreate(title="Slow Query Alert", description="Query duration > 10s")
    incident = create_or_deduplicate_incident(db=db_session, data=data, user_id=admin_user.id)

    # Step 1: Transition to investigating
    updated = update_incident(
        db=db_session,
        incident_id=incident.id,
        update_data=IncidentUpdate(status=IncidentStatus.investigating),
        user_id=admin_user.id,
    )
    assert updated.status == IncidentStatus.investigating
    assert updated.resolved_at is None

    # Step 2: Transition to resolved with notes
    resolved = update_incident(
        db=db_session,
        incident_id=incident.id,
        update_data=IncidentUpdate(
            status=IncidentStatus.resolved,
            resolution_notes="Created missing composite index.",
        ),
        user_id=admin_user.id,
    )
    assert resolved.status == IncidentStatus.resolved
    assert resolved.resolved_at is not None
    assert resolved.resolution_notes == "Created missing composite index."


# --- 2. Secret Redaction & Log Ingestion Tests ---

def test_secret_redaction():
    raw_text = "Failed connect to postgresql://user:SuperSecretPassword123@localhost:5432/db with password=MyPlainPassword and token=abc123xyz"
    clean, was_redacted = redact_secrets(raw_text)
    assert was_redacted is True
    assert "SuperSecretPassword123" not in clean
    assert "MyPlainPassword" not in clean
    assert "[REDACTED]" in clean


def test_analyze_sample_logs():
    res = analyze_sample_logs("test-db.log")
    assert res.total_lines > 0
    assert res.error_count > 0
    # Confirm every entry in entries has sanitized credentials
    for entry in res.entries:
        assert "SuperSecretPassword123" not in entry.message


# --- 3. API Endpoints Integration Tests ---

def test_list_incidents_and_summary_api(client, db_session, viewer_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: viewer_user

    # Add an incident
    db_session.add(Incident(
        title="Disk Space Warning",
        description="Usage 88%",
        severity=IncidentSeverity.medium,
        status=IncidentStatus.open,
        source="monitoring",
        instance_id=sample_instance.id,
    ))
    db_session.commit()

    # Test list
    res_list = client.get("/api/v1/incidents/")
    assert res_list.status_code == 200
    assert len(res_list.json()) == 1

    # Test summary
    res_sum = client.get("/api/v1/incidents/summary")
    assert res_sum.status_code == 200
    assert res_sum.json()["total_open"] == 1


def test_create_incident_viewer_forbidden(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    payload = {"title": "Test Incident", "description": "Desc"}
    res = client.post("/api/v1/incidents/", json=payload)
    assert res.status_code == 403


def test_logs_analyze_endpoint(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.get("/api/v1/logs/analyze")
    assert res.status_code == 200
    data = res.json()
    assert "entries" in data
    assert len(data["entries"]) > 0
