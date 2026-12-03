from app.db.base import Base

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Integer, Text, Numeric, DateTime, func, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

class BasinParameters(Base):
    __tablename__ = "basin_parameters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    basin_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basins.uid", ondelete="CASCADE"), index=True, nullable=False)

    infiltration_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    exposed_surface_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    runoff_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    soil_moisture_capacity_in_mm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    baseflow_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)

    # ET Constants, empty -> fallback to settings, then FAO_ET_DEFAULTS
    soil_heat_flux_density: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    shortcut_constant: Mapped[Decimal | None] = mapped_column(Numeric(8, 6), nullable=True)
    correction_factor: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    aerodynamic_roughness_multiplier: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    static_buoyancy_constant: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    wind_sensitivity_scaling_factor: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)

    # pre processor data / geo astronomical data
    angstrom_regression_constant: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    albedo: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)