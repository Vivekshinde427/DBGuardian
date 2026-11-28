"""
Backend tests: Phase 3 — SQL Workbench (Read-Only Safety, Query Execution, and History).
Tests SQL validator, execution service, rejection of forbidden operations, and API endpoints.
"""

import pytest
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
from app.models.query_history import QueryHistory
from app.services.workbench_service import (
    validate_read_only_sql,
    execute_workbench_query,
    SQLValidationError,
)
from app.schemas.workbench import QueryExecuteRequest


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
def viewer_user(db_session):
    user = User(
        username="viewer_sql",
        email="viewer_sql@test.local",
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
        name="pg-lab-test",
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


# --- 1. SQL Validator Unit Tests (Strict Safety Rules) ---

def test_validator_accepts_valid_select():
    valid_sqls = [
        "SELECT 1;",
        "SELECT * FROM users WHERE id = 1",
        "SELECT COUNT(*), status FROM health_checks GROUP BY status",
        "  select id, name from database_instances;  ",
        "WITH cte AS (SELECT 1 AS val) SELECT * FROM cte;",
    ]
    for sql in valid_sqls:
        cleaned = validate_read_only_sql(sql)
        assert cleaned.upper().startswith("SELECT") or cleaned.upper().startswith("WITH")


def test_validator_rejects_empty():
    with pytest.raises(SQLValidationError, match="cannot be empty"):
        validate_read_only_sql("   ")
    with pytest.raises(SQLValidationError, match="contains only comments"):
        validate_read_only_sql("-- just a comment\n/* block */")


def test_validator_rejects_multi_statement():
    with pytest.raises(SQLValidationError, match="Multi-statement"):
        validate_read_only_sql("SELECT 1; DROP TABLE users;")
    with pytest.raises(SQLValidationError, match="Multi-statement"):
        validate_read_only_sql("SELECT 1; SELECT 2;")


def test_validator_rejects_ddl():
    destructive_ddl = [
        "DROP TABLE users;",
        "ALTER TABLE users ADD COLUMN hacked text;",
        "CREATE TABLE test (id int);",
        "TRUNCATE TABLE health_checks;",
    ]
    for sql in destructive_ddl:
        with pytest.raises(SQLValidationError):
            validate_read_only_sql(sql)


def test_validator_rejects_dml():
    destructive_dml = [
        "INSERT INTO users (username) VALUES ('hacker');",
        "UPDATE users SET is_active = false;",
        "DELETE FROM database_instances WHERE id = 1;",
    ]
    for sql in destructive_dml:
        with pytest.raises(SQLValidationError):
            validate_read_only_sql(sql)


def test_validator_rejects_admin_and_privilege_commands():
    admin_commands = [
        "GRANT ALL PRIVILEGES ON users TO public;",
        "REVOKE SELECT ON users FROM public;",
        "VACUUM FULL;",
        "EXECUTE my_plan;",
        "SET statement_timeout = 0;",
    ]
    for sql in admin_commands:
        with pytest.raises(SQLValidationError):
            validate_read_only_sql(sql)


# --- 2. Target Database Constraint Tests ---

def test_rejects_execution_against_app_database(db_session, app_instance, viewer_user):
    req = QueryExecuteRequest(instance_id=app_instance.id, sql="SELECT 1;")
    with pytest.raises(SQLValidationError, match="cannot be executed against the application database"):
        execute_workbench_query(db=db_session, instance=app_instance, request=req, user_id=viewer_user.id)


# --- 3. Query Execution & History Recording Tests ---

def test_execute_workbench_query_success_simulated(db_session, lab_instance, viewer_user):
    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_result = MagicMock()

    mock_result.returns_rows = True
    mock_result.keys.return_value = ["id", "username", "status"]
    mock_result.fetchmany.return_value = [
        (1, "alice", "active"),
        (2, "bob", "active"),
    ]

    mock_conn.execute.return_value = mock_result
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    req = QueryExecuteRequest(instance_id=lab_instance.id, sql="SELECT id, username, status FROM users;", row_limit=10)

    with patch("app.services.workbench_service.create_engine", return_value=mock_engine):
        res = execute_workbench_query(db=db_session, instance=lab_instance, request=req, user_id=viewer_user.id)

    assert res.row_count == 2
    assert res.columns == ["id", "username", "status"]
    assert res.truncated is False
    assert res.duration_ms >= 0.0

    # Verify query history record was persisted
    history = db_session.query(QueryHistory).all()
    assert len(history) == 1
    assert history[0].status == "success"
    assert history[0].row_count == 2
    assert history[0].instance_id == lab_instance.id
    assert history[0].user_id == viewer_user.id


def test_execute_workbench_query_row_limit_truncation(db_session, lab_instance, viewer_user):
    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_result = MagicMock()

    mock_result.returns_rows = True
    mock_result.keys.return_value = ["num"]
    # Return 3 rows when limit is 2 -> should truncate
    mock_result.fetchmany.return_value = [(1,), (2,), (3,)]

    mock_conn.execute.return_value = mock_result
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    req = QueryExecuteRequest(instance_id=lab_instance.id, sql="SELECT generate_series(1, 100);", row_limit=2)

    with patch("app.services.workbench_service.create_engine", return_value=mock_engine):
        res = execute_workbench_query(db=db_session, instance=lab_instance, request=req, user_id=viewer_user.id)

    assert res.row_count == 2
    assert res.truncated is True


# --- 4. API Endpoint Integration Tests ---

def test_api_execute_endpoint_validates_and_rejects_bad_query(client, db_session, lab_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user

    # Forbidden DROP query
    payload = {
        "instance_id": lab_instance.id,
        "sql": "DROP TABLE test;",
    }
    response = client.post("/api/v1/workbench/execute", json=payload)
    assert response.status_code == 400
    assert "Only SELECT queries are allowed" in response.json()["detail"]


def test_api_workbench_history_endpoint(client, db_session, lab_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user

    # Add a history item
    db_session.add(QueryHistory(
        user_id=viewer_user.id,
        instance_id=lab_instance.id,
        query_text="SELECT version();",
        status="success",
        duration_ms=4.5,
        row_count=1,
    ))
    db_session.commit()

    response = client.get("/api/v1/workbench/history")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["query_text"] == "SELECT version();"
    assert items[0]["status"] == "success"
