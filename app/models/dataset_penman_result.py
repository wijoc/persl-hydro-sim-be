from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, DateTime, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class DatasetPenmanResult(Base):
    __tablename__ = "dataset_penman_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    dataset_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.uid", ondelete="CASCADE"), index=True, nullable=False)

    result_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periode_index: Mapped[int] = mapped_column(Integer, nullable=False)

    result_saturation_vapor_pressure: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_actual_vapor_pressure: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_solar_declination_angle: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_sunset_hour_angle: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_extraterrestrial_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_solar_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_sun_shine_hours: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_sunlight_fraction: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_net_solar_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_net_short_wave_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_clear_sky_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    result_net_longwave_radiation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)

    validated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)