"""SQLAlchemy declarative base — import all models here so Alembic can find them."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import all models so Alembic sees them in metadata
from app.models import (
    user,
    database_instance,
    health_check,
    query_history,
    incident,
    audit_log,
    job_run,
    backup_record,
)  # noqa: F401, E402

