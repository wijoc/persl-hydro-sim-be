import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Integer, Numeric, DateTime, String, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_results.uid", ondelete="CASCADE"), index=True, nullable=False)
    simulation_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_results.uid", ondelete="CASCADE"), index=True, nullable=False)
    calibration_uid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_results.uid", ondelete="CASCADE"), index=True, nullable=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(10), nullable=False) # csv, pdf
    file_size: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False) # in KB
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
