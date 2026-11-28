"""
Backend tests: Phase 2 — Data Model, Instances CRUD, Health Checks, and Monitoring.
Tests database models, services, and endpoints using an in-memory SQLite database.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock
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
from app.services.health_service import run_health_check, get_health_summary


# --- Test DB Setup (SQLite in-memory with StaticPool) ---
TEST_SQLITE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_SQLITE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """Create fresh tables for every test and tear down after."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """FastAPI TestClient with overridden get_db and current_user."""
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
        username="admin_tester",
        email="admin@test.local",
        hashed_password="hashed_secret",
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
        username="viewer_tester",
        email="viewer@test.local",
        hashed_password="hashed_secret",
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
        name="pg-lab-test",
        host="127.0.0.1",
        port=5432,
        db_name="dbguardian_lab",
        db_user="dbguardian_user",
        description="Local PostgreSQL lab sandbox",
        is_active=True,
    )
    db_session.add(instance)
    db_session.commit()
    db_session.refresh(instance)
    return instance


# --- 1. Database Instance CRUD Tests ---

def test_list_instances(client, db_session, sample_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    response = client.get("/api/v1/instances/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "pg-lab-test"
    assert data[0]["port"] == 5432


def test_create_instance_as_admin(client, db_session, admin_user):
    app.dependency_overrides[get_current_user] = lambda: admin_user
    payload = {
        "name": "pg-analytics-node",
        "host": "analytics.local",
        "port": 5433,
        "db_name": "analytics_db",
        "db_user": "analyst_svc",
        "description": "Secondary analytics read replica",
    }
    response = client.post("/api/v1/instances/", json=payload)
    assert response.status_code == 201
    created = response.json()
    assert created["id"] is not None
    assert created["name"] == "pg-analytics-node"
    assert created["port"] == 5433


def test_create_instance_duplicate_name_rejected(client, db_session, admin_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: admin_user
    payload = {
        "name": "pg-lab-test",  # duplicate
        "host": "other.local",
        "port": 5432,
        "db_name": "other_db",
        "db_user": "other_user",
    }
    response = client.post("/api/v1/instances/", json=payload)
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]


def test_create_instance_forbidden_for_viewer(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    payload = {
        "name": "pg-forbidden",
        "host": "forbidden.local",
        "port": 5432,
        "db_name": "forbid",
        "db_user": "forbid",
    }
    response = client.post("/api/v1/instances/", json=payload)
    assert response.status_code == 403


def test_get_instance_by_id_found_and_not_found(client, db_session, viewer_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res_found = client.get(f"/api/v1/instances/{sample_instance.id}")
    assert res_found.status_code == 200
    assert res_found.json()["name"] == "pg-lab-test"

    res_not_found = client.get("/api/v1/instances/99999")
    assert res_not_found.status_code == 404


def test_update_instance(client, db_session, admin_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: admin_user
    update_payload = {"description": "Updated lab description", "port": 5435}
    response = client.patch(f"/api/v1/instances/{sample_instance.id}", json=update_payload)
    assert response.status_code == 200
    updated = response.json()
    assert updated["description"] == "Updated lab description"
    assert updated["port"] == 5435


def test_delete_instance_soft_delete(client, db_session, admin_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: admin_user
    res_del = client.delete(f"/api/v1/instances/{sample_instance.id}")
    assert res_del.status_code == 204

    # Verify instance is now inactive and omitted from list
    res_list = client.get("/api/v1/instances/")
    assert res_list.status_code == 200
    assert len(res_list.json()) == 0


# --- 2. Health Check Engine & Service Tests ---

def test_run_health_check_unavailable_database(db_session, sample_instance):
    """
    Controlled unavailable test: point to an unopen port, verify that
    it records HealthStatus.unavailable with non-null response_time_ms and error message.
    """
    sample_instance.port = 54399  # Nothing listening
    record = run_health_check(db=db_session, instance=sample_instance)
    assert record.status == HealthStatus.unavailable
    assert record.response_time_ms is not None
    assert record.response_time_ms >= 0.0
    assert record.error_message is not None
    assert record.instance_id == sample_instance.id


def test_run_health_check_healthy_simulated(db_session, sample_instance):
    """
    Controlled healthy test: mock create_engine to simulate healthy PostgreSQL stats.
    """
    mock_engine = MagicMock()
    mock_conn = MagicMock()

    # Mock scalar() responses: 1) version, 2) active_connections, 3) max_connections
    mock_conn.execute.side_effect = [
        MagicMock(scalar=lambda: "PostgreSQL 16.2 on x86_64"),
        MagicMock(scalar=lambda: 5),
        MagicMock(scalar=lambda: 100),
    ]
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    with patch("app.services.health_service.create_engine", return_value=mock_engine):
        record = run_health_check(db=db_session, instance=sample_instance)

    assert record.status == HealthStatus.healthy
    assert record.db_version == "PostgreSQL 16.2 on x86_64"
    assert record.active_connections == 5
    assert record.max_connections == 100
    assert record.error_message is None
    assert record.response_time_ms is not None


def test_health_check_summary_and_uptime_calculation(db_session, sample_instance):
    """Verify that get_health_summary calculates correct 24h uptime percentage."""
    now = datetime.now(timezone.utc)
    # Add 3 healthy checks and 1 unavailable check
    for _ in range(3):
        db_session.add(HealthCheck(
            instance_id=sample_instance.id,
            checked_at=now,
            status=HealthStatus.healthy,
            response_time_ms=12.5,
        ))
    db_session.add(HealthCheck(
        instance_id=sample_instance.id,
        checked_at=now,
        status=HealthStatus.unavailable,
        response_time_ms=50.0,
        error_message="Connection refused",
    ))
    db_session.commit()

    summaries = get_health_summary(db_session)
    assert len(summaries) == 1
    summary = summaries[0]
    assert summary.instance_name == "pg-lab-test"
    # 3 out of 4 healthy = 75.0%
    assert summary.uptime_pct_24h == 75.0


def test_health_check_history_endpoint(client, db_session, viewer_user, sample_instance):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    # Add a check record
    db_session.add(HealthCheck(
        instance_id=sample_instance.id,
        checked_at=datetime.now(timezone.utc),
        status=HealthStatus.healthy,
        response_time_ms=14.2,
    ))
    db_session.commit()

    response = client.get(f"/api/v1/health-checks/{sample_instance.id}/history?limit=10")
    assert response.status_code == 200
    records = response.json()
    assert len(records) == 1
    assert records[0]["status"] == "healthy"
    assert records[0]["response_time_ms"] == 14.2
