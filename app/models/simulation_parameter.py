from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class SimulationParameter(Base):
    __tablename__ = "simulation_parameters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    project_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), Index=True, nullable=False)

    infiltration_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    soil_moisture_capacity_mm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    baseflow_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    exposed_surface_factor: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    runoff_coefficient: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)

    initial_soil_moisture: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    initial_groundwater_storage: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)