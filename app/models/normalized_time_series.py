from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, String, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class NormalizedTimeSeries(Base):
    __tablename__ = "normalized_time_series"
    __table_args__ = (Index("idx_dataset_date", "dataset_uid", "date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    dataset_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.uid", ondelete="CASCADE"), index=True, nullable=False)

    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periode_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1) # 1: for first part of the month (0-14), 2: second part of the month (15-30/31)
    total_days: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution: Mapped[str] = mapped_column(String(20), nullable=False) # biweekly, monthly

    rainy_days: Mapped[int] = mapped_column(Integer, nullable=False) # count of rainy days in the periode, 0 if no rainy days, 1 if row data is daily and rain, 0-31 if row data is monthly, 0-15 if row data is biweekly
    rainfall_in_mm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    evapotranspiration_in_mm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    sun_shine_hours: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    sunlight_fraction: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    solar_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    # temperature_min: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # temperature_max: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # temperature_avg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # humidity_percentage_min: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # humidity_percentage_max: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # humidity_percentage_avg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # wind_speed_min: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # wind_speed_max: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # wind_speed_avg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, default=None)
    # pressure_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    # pressure_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    # pressure_avg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    # solar_radiation_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    # solar_radiation_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    # solar_radiation_avg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, default=None)
    observed_discharge_q: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)