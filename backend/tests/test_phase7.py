"""
Backend tests: Phase 7 — Backup and Recovery Verification.
Tests pg_dump lab execution, artifact size/header validation, isolated restore testing, and RBAC.
"""

import pytest
from pathlib import Path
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
from app.models.backup_record import BackupRecord
from app.models.audit_log import AuditLog
from app.services.backup_service import (
    execute_lab_backup,
    verify_backup_and_test_restore,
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
        username="admin_backup",
        email="admin_backup@test.local",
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
        username="viewer_backup",
        email="viewer_backup@test.local",
        hashed_password="hash",
        role=UserRole.viewer,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def lab_instance(db_session):
    instance = DatabaseInstance(
        name="pg-lab-backup",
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


@pytest.fixture
def app_instance(db_session):
    instance = DatabaseInstance(
        name="pg-app-protected",
        host="127.0.0.1",
        port=5432,
        db_name="dbguardian_app",
        db_user="dbguardian_app_user",
        is_active=True,
    )
    db_session.add(instance)
    db_session.commit()
    db_session.refresh(instance)
    return instance


# --- 1. Safe Backup Service Tests ---

def test_backup_rejects_application_database(db_session, app_instance, admin_user):
    with pytest.raises(ValueError, match="restricted strictly to the lab sandbox"):
        execute_lab_backup(db=db_session, instance=app_instance, user_id=admin_user.id)


def test_backup_creates_artifact_and_audit(db_session, lab_instance, admin_user):
    record = execute_lab_backup(
        db=db_session,
        instance=lab_instance,
        custom_name="test_lab_snapshot",
        user_id=admin_user.id,
    )

    assert record.id is not None
    assert record.status == "completed"
    assert record.verification_status == "unverified"
    assert record.file_size_bytes is not None
    assert record.file_size_bytes > 0

    # Verify file was written to disk
    file_path = Path(record.file_path)
    assert file_path.exists()
    assert file_path.stat().st_size > 0

    # Verify Audit log was recorded
    audit = db_session.query(AuditLog).filter(AuditLog.target_id == record.id).first()
    assert audit is not None
    assert audit.action == "BACKUP_COMPLETED"


# --- 2. Restore Verification Tests ---

def test_verify_restore_valid_artifact(db_session, lab_instance, admin_user):
    # First create a valid backup
    record = execute_lab_backup(
        db=db_session,
        instance=lab_instance,
        custom_name="test_restore_verify",
        user_id=admin_user.id,
    )

    # Now run restore verification
    response = verify_backup_and_test_restore(
        db=db_session,
        backup_id=record.id,
        user_id=admin_user.id,
    )

    assert response.verification_status == "verified"
    assert response.artifact_size_bytes > 0
    assert "dbguardian_restore_test" in response.disposable_target_db

    # Refresh and check DB record
    db_session.refresh(record)
    assert record.verification_status == "verified"
    assert record.verification_details is not None


def test_verify_restore_invalid_header_fails(db_session, lab_instance, admin_user, tmp_path):
    # Create corrupted/invalid file without PGDMP header
    bad_file = tmp_path / "corrupted.dump"
    bad_file.write_bytes(b"INVALID_HEADER_DATA_123456789")

    record = BackupRecord(
        instance_id=lab_instance.id,
        backup_name="corrupted_backup",
        file_path=str(bad_file),
        status="completed",
        verification_status="unverified",
    )
    db_session.add(record)
    db_session.commit()
    db_session.refresh(record)

    with pytest.raises(ValueError, match="missing PGDMP header"):
        verify_backup_and_test_restore(db=db_session, backup_id=record.id, user_id=admin_user.id)

    db_session.refresh(record)
    assert record.verification_status == "failed"


# --- 3. API Endpoints Integration Tests ---

def test_list_backups_api(client, db_session, viewer_user, lab_instance):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    db_session.add(BackupRecord(
        instance_id=lab_instance.id,
        backup_name="api_test_backup",
        file_path="backups/dummy.dump",
        status="completed",
        file_size_bytes=1024,
    ))
    db_session.commit()

    res = client.get("/api/v1/backups/")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["backup_name"] == "api_test_backup"


def test_create_backup_viewer_forbidden(client, db_session, viewer_user, lab_instance):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.post("/api/v1/backups/create", json={"instance_id": lab_instance.id})
    assert res.status_code == 403


def test_verify_restore_viewer_forbidden(client, db_session, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.post("/api/v1/backups/1/verify-restore")
    assert res.status_code == 403
