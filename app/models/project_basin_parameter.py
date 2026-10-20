from decimal import Decimal
from typing import List
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, JSON, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class ProjectBasinParameter(Base):
    __tablename__ = "project_basin_parameters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), index=True, nullable=False)

    infiltration_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=Decimal(0.5))
    runoff_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=Decimal(0.5))
    soil_moisture_capacity_mm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal(200.00))
    baseflow_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=Decimal(0.3))
    exposed_surface_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=Decimal(0.5))

    # ET Constants
    soil_heat_flux_density: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    shortcut_constant: Mapped[Decimal] = mapped_column(Numeric(8, 6), nullable=False)
    correction_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    aerodynamic_roughness_multiplier: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    static_buoyancy_constant: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    wind_sensitivity_scaling_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)

    # pre processor data / geo astronomical data
    angstrom_regression_constant: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    albedo: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    
    basin_default_parameters: Mapped[List[str]] = mapped_column(JSON, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)