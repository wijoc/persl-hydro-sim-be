from decimal import Decimal
import uuid
from datetime import datetime

from sqlalchemy import Integer, Text, DateTime, func, ForeignKey, Index, String, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class DatasetTimeSeriesInputHistory(Base):
    __tablename__ = "dataset_time_series_input_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    dataset_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.uid", ondelete="CASCADE"), index=True, nullable=False)
    timeseries_uid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("dataset_time_series.uid", ondelete="CASCADE"), index=True, nullable=True)

    input_type: Mapped[str] = mapped_column(String(50), nullable=False, default="upsert") # add, update, upsert, delete
    input_source: Mapped[str] = mapped_column(String(50), nullable=False, default="upload") # form, upload
    source_file: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    inputted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
