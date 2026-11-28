"""Health check service: performs real PostgreSQL connectivity checks."""

import time
from datetime import datetime, timezone, timedelta
from typing import List

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models.database_instance import DatabaseInstance
from app.models.health_check import HealthCheck, HealthStatus
from app.schemas.health_check import HealthCheckSummary

# Thresholds
DEGRADED_RESPONSE_MS = 500.0  # above this → degraded


def _build_dsn(instance: DatabaseInstance, password: str = "") -> str:
    """
    Build a connection string for a monitored instance.
    Password is intentionally not stored in the DB; for the lab instance
    it comes from app settings at runtime.
    """
    return (
        f"postgresql+psycopg://{instance.db_user}:{password}"
        f"@{instance.host}:{instance.port}/{instance.db_name}"
    )


def run_health_check(db: Session, instance: DatabaseInstance, password: str = "") -> HealthCheck:
    """
    Connect to the instance, measure response time, fetch basic stats,
    persist the result, and return the HealthCheck record.
    """
    start = time.monotonic()
    status = HealthStatus.unavailable
    error_message = None
    db_version = None
    active_connections = None
    max_connections = None

    try:
        dsn = _build_dsn(instance, password)
        check_engine = create_engine(dsn, pool_pre_ping=False, connect_args={"connect_timeout": 5})
        with check_engine.connect() as conn:
            db_version = conn.execute(text("SELECT version()")).scalar()
            active_connections = conn.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database()"
                )
            ).scalar()
            max_connections = conn.execute(
                text("SHOW max_connections")
            ).scalar()
        check_engine.dispose()

        elapsed_ms = (time.monotonic() - start) * 1000
        status = (
            HealthStatus.healthy
            if elapsed_ms <= DEGRADED_RESPONSE_MS
            else HealthStatus.degraded
        )
    except Exception as exc:
        elapsed_ms = (time.monotonic() - start) * 1000
        error_message = str(exc)[:500]

    record = HealthCheck(
        instance_id=instance.id,
        status=status,
        response_time_ms=round(elapsed_ms, 2),
        error_message=error_message,
        db_version=db_version,
        active_connections=int(active_connections) if active_connections is not None else None,
        max_connections=int(max_connections) if max_connections is not None else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_health_summary(db: Session) -> List[HealthCheckSummary]:
    """Return the latest status + 24h uptime for all active instances."""
    from app.models.database_instance import DatabaseInstance as DI
    instances = db.query(DI).filter(DI.is_active == True).all()  # noqa: E712
    results = []

    for inst in instances:
        latest = (
            db.query(HealthCheck)
            .filter(HealthCheck.instance_id == inst.id)
            .order_by(HealthCheck.checked_at.desc())
            .first()
        )

        since_24h = datetime.now(timezone.utc) - timedelta(hours=24)
        checks_24h = (
            db.query(HealthCheck)
            .filter(
                HealthCheck.instance_id == inst.id,
                HealthCheck.checked_at >= since_24h,
            )
            .all()
        )
        uptime_pct = None
        if checks_24h:
            healthy = sum(1 for c in checks_24h if c.status == HealthStatus.healthy)
            uptime_pct = round((healthy / len(checks_24h)) * 100, 1)

        results.append(
            HealthCheckSummary(
                instance_id=inst.id,
                instance_name=inst.name,
                latest_status=latest.status if latest else None,
                latest_checked_at=latest.checked_at if latest else None,
                latest_response_time_ms=latest.response_time_ms if latest else None,
                uptime_pct_24h=uptime_pct,
            )
        )
    return results

