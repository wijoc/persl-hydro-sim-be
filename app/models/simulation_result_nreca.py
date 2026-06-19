from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class SimulationResultNreca(Base):
    __tablename__ = "simulation_result_nrecas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    result_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_results.uid", ondelete="CASCADE"), Index=True, nullable=False)

    close_month_soil_moisture: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    close_month_groundwater_storage: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    final_nominal_moisture_capacity: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    moisture_ratio: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    actual_evapotranspiration: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    water_balance_excess: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    groundwater_recharge: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    direct_runoff: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    baseflow: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    total_run_off_discharge: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)