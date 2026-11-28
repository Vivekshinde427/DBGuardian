"""BackupRecord model — tracks database backups, artifact sizes, and restore verification tests."""

from datetime import datetime, timezone
from sqlalchemy import String, Integer, BigInteger, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class BackupRecord(Base):
    __tablename__ = "backup_records"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    instance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("database_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    backup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # in_progress, completed, failed
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")  # unverified, verified, failed
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    instance: Mapped["DatabaseInstance"] = relationship("DatabaseInstance")  # noqa: F821
