import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Integer, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class BasinSoilTypeRelation(Base):
    __tablename__ = "basin_soil_type_relations"
    __table_args__ = (
        Index("idx_basin_soil_type", "basin_uid", "soil_type_uid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    basin_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basins.uid", ondelete="CASCADE"), nullable=False)
    soil_type_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basin_soil_types.uid", ondelete="CASCADE"), nullable=False)