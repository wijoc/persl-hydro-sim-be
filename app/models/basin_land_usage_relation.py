import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Integer, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class BasinLandUsageRelation(Base):
    __tablename__ = "basin_land_usage_relations"
    __table_args__ = (
        Index("idx_basin_land_usage", "basin_uid", "land_usage_uid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    basin_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basins.uid", ondelete="CASCADE"), nullable=False)
    land_usage_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basin_land_usages.uid", ondelete="CASCADE"), nullable=False)