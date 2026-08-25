import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, func, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class DatasetNormalizationHistory(Base):
    __tablename__ = "dataset_normalization_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.uid", ondelete="CASCADE"), index=True, nullable=False)
    
    mode: Mapped[str] = mapped_column(String(20), nullable=False) # automatic, manual
    old_status: Mapped[str] = mapped_column(String(50), nullable=False)
    process_status: Mapped[str] = mapped_column(String(50), nullable=False) # error, success
    comment: Mapped[str | None] = mapped_column(Text, nullable=True) # error message or other info
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
