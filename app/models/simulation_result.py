from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class SimulationResult(Base):
    __tablename__ = "simulation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    simulation_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulations.uid", ondelete="CASCADE"), Index=True, nullable=False)
    simulation_parameter_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_parameters.uid", ondelete="CASCADE"), Index=True, nullable=False)

    result_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periode_index: Mapped[int] = mapped_column(Integer, nullable=False)
    rainy_days: Mapped[int] = mapped_column(Integer, nullable=False) # count of rainy days in the periode, 0 if no rainy days, 1 if row data is daily and rain, 0-31 if row data is monthly, 0-15 if row data is biweekly
    rainfall_in_mm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    evapotranspiration_in_mm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    observed_discharge_q: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)