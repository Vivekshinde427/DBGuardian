"""DatabaseInstance model — tracks monitored PostgreSQL connections."""

from datetime import datetime, timezone
from sqlalchemy import String, Integer, Boolean, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DatabaseInstance(Base):
    __tablename__ = "database_instances"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False)
    port: Mapped[int] = mapped_column(Integer, default=5432, nullable=False)
    db_name: Mapped[str] = mapped_column(String(128), nullable=False)
    # NOTE: credentials never stored in plaintext; we store an env-var reference or DSN alias
    db_user: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    health_checks: Mapped[list["HealthCheck"]] = relationship(  # noqa: F821
        "HealthCheck", back_populates="instance", cascade="all, delete-orphan"
    )

