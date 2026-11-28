"""HealthCheck model — stores timestamped connectivity check results."""

import enum
from datetime import datetime, timezone
from sqlalchemy import String, Enum, Float, Integer, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class HealthStatus(str, enum.Enum):
    healthy = "healthy"
    degraded = "degraded"
    unavailable = "unavailable"


class HealthCheck(Base):
    __tablename__ = "health_checks"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    instance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("database_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    status: Mapped[HealthStatus] = mapped_column(Enum(HealthStatus), nullable=False)
    response_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    db_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    active_connections: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_connections: Mapped[int | None] = mapped_column(Integer, nullable=True)

    instance: Mapped["DatabaseInstance"] = relationship(  # noqa: F821
        "DatabaseInstance", back_populates="health_checks"
    )

