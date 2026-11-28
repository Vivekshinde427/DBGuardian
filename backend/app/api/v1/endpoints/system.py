"""System info endpoint (DB version, connection stats)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/db-info")
def db_info(
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
):
    """Return basic PostgreSQL version and runtime stats for the app database."""
    try:
        version = db.execute(text("SELECT version()")).scalar()
        conns = db.execute(
            text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
        ).scalar()
        return {
            "db_version": version,
            "active_connections": conns,
        }
    except Exception as exc:
        return {"error": str(exc)}

