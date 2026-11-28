"""
Backend tests: Phase 1 — imports, config, security utilities, and app startup.
These tests do NOT require a live database connection.
"""

import pytest
from fastapi.testclient import TestClient


# --- Config tests ---

def test_settings_load():
    from app.core.config import settings
    assert settings.algorithm == "HS256"
    assert settings.access_token_expire_minutes > 0
    assert "postgresql" in settings.app_db_url


# --- Security tests ---

def test_password_hashing():
    from app.core.security import hash_password, verify_password
    pw = "SuperSecret123!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed)
    assert not verify_password("wrong", hashed)


def test_create_and_decode_token():
    from app.core.security import create_access_token, decode_access_token
    token = create_access_token({"sub": "testuser", "role": "viewer"})
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "testuser"
    assert payload["role"] == "viewer"


def test_invalid_token_returns_none():
    from app.core.security import decode_access_token
    result = decode_access_token("not.a.valid.token")
    assert result is None


# --- App startup test (no DB required for /health) ---

def test_health_endpoint():
    from app.main import app
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "DBGuardian API"


# --- Schema validation tests ---

def test_user_create_schema_rejects_short_password():
    from pydantic import ValidationError
    from app.schemas.user import UserCreate
    with pytest.raises(ValidationError):
        UserCreate(username="admin", email="a@b.com", password="short")


def test_instance_create_schema_rejects_bad_port():
    from pydantic import ValidationError
    from app.schemas.database_instance import DatabaseInstanceCreate
    with pytest.raises(ValidationError):
        DatabaseInstanceCreate(
            name="test", host="localhost", port=99999,
            db_name="mydb", db_user="user"
        )


# --- Router registration test ---

def test_api_routes_registered():
    from app.main import app
    routes = [r.path for r in app.routes]
    assert "/api/v1/auth/login" in routes
    assert "/api/v1/instances/" in routes
    assert "/health" in routes

