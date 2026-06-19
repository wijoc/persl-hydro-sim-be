import uuid
from decimal import Decimal

from sqlalchemy import Integer, Numeric, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class BasinInfiltrationCoefficientMatrix(Base):
    __tablename__ = "basin_infiltration_coefficient_matrix"
    __table_args__ = (
        Index("idx_basin_infiltration_matrix", "soil_type_uid", "land_usage_uid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    soil_type_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basin_soil_types.uid", ondelete="CASCADE"), nullable=False)
    land_usage_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basin_land_usages.uid", ondelete="CASCADE"), nullable=False)
    infiltration_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)