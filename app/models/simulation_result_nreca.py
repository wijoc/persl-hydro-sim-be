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
    result_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulation_results.uid", ondelete="CASCADE"), index=True, nullable=False)

    start_soil_moisture: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    end_soil_moisture: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    start_groundwater_storage: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # end_period_groundwater_storage: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    actual_evapotranspiration: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    moisture_ratio: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    net_input: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    nominal: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    water_balance: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    water_excess: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    excess_moisture_ratio: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    delta_ss: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    direct_surface_flow: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    recharge: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    groundwater_storage: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    groundwater_flow: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    groundwater_storage_end: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    total_discharge: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    total_run_off: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    # Dependable flow, flow exceeded n% of the time within the year (m3/s)
    q20: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    q50: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    q80: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)