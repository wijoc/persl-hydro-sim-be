import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, func, ForeignKey, ForeignKeyConstraint, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        # Basin must belong to the dataset's organization
        ForeignKeyConstraint(["basin_uid", "organization_uid"], ["basins.uid", "basins.organization_uid"], name = "fk_datasets_basin_same_org"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="RESTRICT"), index=True, nullable=False)
    # project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), index=True, nullable=False)
    basin_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basins.uid", ondelete="CASCADE"), index=True, nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    et_source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    input_resolution: Mapped[str] = mapped_column(String(20), nullable=False, default="daily") # daily, biweekly, monthly
    normalization_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="automatic")
    normalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
