import uuid
from datetime import datetime

from sqlalchemy import Integer, BigInteger, JSON, DateTime, String, func, ForeignKey, ForeignKeyConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Report(Base):
    """A generated report file, kept on disk until expires_at (see docs/report_generation.md)."""
    __tablename__ = "reports"
    __table_args__ = (
        # Project must belong to the report's organization
        ForeignKeyConstraint(["project_uid", "organization_uid"], ["projects.uid", "projects.organization_uid"], name = "fk_reports_project_same_org"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="RESTRICT"), index=True, nullable=False)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), index=True, nullable=False)

    # Baseline simulation the discharge sections were read from, null when no such section was selected
    simulation_uid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("simulations.uid", ondelete="SET NULL"), index=True, nullable=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(10), nullable=False) # pdf, csv, xlsx, json
    sections: Mapped[list[str]] = mapped_column(JSON, nullable=False) # ReportSection values, in report order
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False) # in bytes
    file_path: Mapped[str] = mapped_column(String(255), nullable=False) # relative to settings.REPORT_STORAGE_DIR

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
