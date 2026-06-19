from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, String, Numeric, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProjectMethodParameter(Base):
    __tablename__ = "project_method_parameters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), Index=True, nullable=False)

    method_name: Mapped[str] = mapped_column(String(30), nullable=False)
    parameter_key: Mapped[str] = mapped_column(String(50), nullable=False)
    parameter_value: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), Index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), Index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), Index=True, nullable=True)
