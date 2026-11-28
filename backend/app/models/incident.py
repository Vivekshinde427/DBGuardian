"""Incident model for tracking database operational failures and outages."""

import enum
from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, Text, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class IncidentSeverity(str, enum.Enum):
    critical = "critical"  # Outage / Service Unavailable
    high = "high"          # Degraded / Replication Lag
    medium = "medium"      # High Memory / Slow Queries
    low = "low"            # Informational / Maintenance notice


class IncidentStatus(str, enum.Enum):
    open = "open"
    investigating = "investigating"
    resolved = "resolved"


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[IncidentSeverity] = mapped_column(Enum(IncidentSeverity), nullable=False, default=IncidentSeverity.medium)
    status: Mapped[IncidentStatus] = mapped_column(Enum(IncidentStatus), nullable=False, default=IncidentStatus.open, index=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="monitoring")  # monitoring, backup, job, manual
    instance_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("database_instances.id", ondelete="CASCADE"), nullable=True, index=True
    )
    assigned_to_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dedup_key: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sla_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    instance: Mapped["DatabaseInstance"] = relationship("DatabaseInstance")  # noqa: F821
    assigned_to: Mapped["User"] = relationship("User")  # noqa: F821
