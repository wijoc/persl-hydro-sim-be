import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import String, Integer, Text, Numeric, DateTime, func, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Basin(Base):
    __tablename__ = "basins"
    __table_args__ = (
        # Target of same-organization composite FKs from datasets and projects
        UniqueConstraint("uid", "organization_uid", name = "uq_basins_uid_organization"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="RESTRICT"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str] = mapped_column(String(50), nullable=False) # Country ISO Code
    region: Mapped[str] = mapped_column(String(255), nullable=False) # 
    river_name: Mapped[str] = mapped_column(String(255), nullable=False)
    river_length: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False) # river length in m

    # split the coordinate, just in case need filtering
    center_latitude: Mapped[Decimal] = mapped_column(Numeric(11, 8), nullable=False)
    center_longitude: Mapped[Decimal] = mapped_column(Numeric(11, 8), nullable=False)

    area_in_m2: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    avg_elevation_in_m: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    slope_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False) # value : draft, active, inactive

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
