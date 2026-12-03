from email.policy import default
from typing import List
import uuid
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, func, ForeignKey, Index, Text, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Simulation(Base):
    __tablename__ = "simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), index=True, nullable=False)
    calibration_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("calibrations.uid", ondelete="CASCADE"), index=True, nullable=True)
    dataset_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.uid", ondelete="CASCADE"), index=True, nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    methods: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled") # scheduled, running, completed, failed

    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    system_version: Mapped[str] = mapped_column(String(255), nullable=False, default="0.0.1")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
