"""
Backend tests: Phase 4 — SQL Performance Analyzer (EXPLAIN, EXPLAIN ANALYZE, and Index Experiment).
"""

import json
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
from app.services.performance_service import (
    explain_query,
    run_index_experiment,
    seed_sample_lab_data,
)
from app.services.workbench_service import SQLValidationError
from app.schemas.performance import ExplainRequest, IndexExperimentRequest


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
        username="admin_perf",
        email="admin_perf@test.local",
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
        username="viewer_perf",
        email="viewer_perf@test.local",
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


# --- 1. Explain Query Service Tests ---

def test_explain_query_parses_json_plan(lab_instance):
    mock_engine = MagicMock()
    mock_conn = MagicMock()

    sample_pg_plan = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "lab_customers",
                "Total Cost": 450.25,
                "Plans": [],
            },
            "Planning Time": 0.15,
            "Execution Time": 14.8,
        }
    ]

    mock_conn.execute.return_value.scalar.return_value = json.dumps(sample_pg_plan)
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    req = ExplainRequest(
        instance_id=lab_instance.id,
        sql="SELECT * FROM lab_customers WHERE country_code = 'IND';",
        analyze=True,
    )

    with patch("app.services.performance_service.create_engine", return_value=mock_engine):
        response = explain_query(instance=lab_instance, request=req)

    assert response.total_cost == 450.25
    assert response.execution_time_ms == 14.8
    assert response.planning_time_ms == 0.15
    assert response.has_seq_scan is True
    assert "Seq Scan" in response.scan_types
    assert len(response.recommendations) > 0


def test_explain_rejects_app_database(app_instance):
    req = ExplainRequest(instance_id=app_instance.id, sql="SELECT 1;", analyze=False)
    with pytest.raises(SQLValidationError, match="cannot be run against the application database"):
        explain_query(instance=app_instance, request=req)


def test_explain_rejects_ddl_and_dml(lab_instance):
    req = ExplainRequest(instance_id=lab_instance.id, sql="DELETE FROM users;", analyze=False)
    with pytest.raises(SQLValidationError):
        explain_query(instance=lab_instance, request=req)


# --- 2. Index Experiment Tests ---

def test_index_experiment_rejects_sql_injection_in_names(lab_instance):
    req = IndexExperimentRequest(
        instance_id=lab_instance.id,
        table_name="lab_customers; DROP TABLE users;",  # injection attempt
        column_name="country_code",
        query_sql="SELECT * FROM lab_customers;",
    )
    with pytest.raises(SQLValidationError, match="Invalid table name"):
        run_index_experiment(instance=lab_instance, request=req)


def test_index_experiment_before_after_comparison(lab_instance):
    mock_engine = MagicMock()
    mock_conn = MagicMock()

    # Plan 1 (before index - Seq Scan)
    before_plan = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Total Cost": 350.0,
            },
            "Execution Time": 25.0,
        }
    ]

    # Plan 2 (after index - Index Scan)
    after_plan = [
        {
            "Plan": {
                "Node Type": "Index Scan",
                "Total Cost": 8.5,
            },
            "Execution Time": 1.25,
        }
    ]

    def mock_execute(sql, *args, **kwargs):
        sql_str = str(sql)
        res_mock = MagicMock()
        if "EXPLAIN" in sql_str and not hasattr(mock_execute, "called_first"):
            mock_execute.called_first = True
            res_mock.scalar.return_value = json.dumps(before_plan)
        elif "EXPLAIN" in sql_str:
            res_mock.scalar.return_value = json.dumps(after_plan)
        else:
            res_mock.scalar.return_value = None
        return res_mock

    mock_conn.execute.side_effect = mock_execute
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    req = IndexExperimentRequest(
        instance_id=lab_instance.id,
        table_name="lab_customers",
        column_name="country_code",
        query_sql="SELECT * FROM lab_customers WHERE country_code = 'IND';",
    )

    with patch("app.services.performance_service.create_engine", return_value=mock_engine):
        result = run_index_experiment(instance=lab_instance, request=req)

    assert result.before_index.scan_type == "Seq Scan"
    assert result.before_index.execution_time_ms == 25.0
    assert result.after_index.scan_type == "Index Scan"
    assert result.after_index.execution_time_ms == 1.25
    assert result.speedup_factor == 20.0
    assert "overhead" in result.tradeoffs_note.lower()


# --- 3. API Endpoints Tests ---

def test_explain_endpoint_success(client, db_session, lab_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user

    mock_response = {
        "plan_format": "json",
        "raw_plan": [{"Plan": {"Node Type": "Result", "Total Cost": 0.01}}],
        "summary": "Plan: Result",
        "total_cost": 0.01,
        "execution_time_ms": 0.05,
        "planning_time_ms": 0.01,
        "scan_types": ["Result"],
        "has_seq_scan": False,
        "recommendations": ["Query plan is efficient"],
    }

    with patch("app.api.v1.endpoints.performance.explain_query", return_value=mock_response):
        res = client.post(
            "/api/v1/performance/explain",
            json={"instance_id": lab_instance.id, "sql": "SELECT 1;", "analyze": False},
        )
    assert res.status_code == 200
    assert res.json()["total_cost"] == 0.01


def test_index_experiment_forbidden_for_viewer(client, db_session, lab_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    payload = {
        "instance_id": lab_instance.id,
        "table_name": "lab_customers",
        "column_name": "country_code",
        "query_sql": "SELECT 1;",
    }
    res = client.post("/api/v1/performance/index-experiment", json=payload)
    assert res.status_code == 403


def test_seed_data_forbidden_for_viewer(client, db_session, lab_instance, viewer_user):
    app.dependency_overrides[get_current_user] = lambda: viewer_user
    res = client.post("/api/v1/performance/seed-sample-data", json={"instance_id": lab_instance.id, "row_count": 1000})
    assert res.status_code == 403
