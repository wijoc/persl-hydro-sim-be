from typing import Any
import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, String, Text, func, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Setting(Base):
    """ Admin managed default values, e.g. ET constants used when a basin leaves them empty.
        Fallback order : basin parameter -> setting value -> hardcoded default (FAO_ET_DEFAULTS)
    """
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)

    key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True) # e.g. albedo, same name as basin parameter column
    value: Mapped[Any | None] = mapped_column(JSONB(none_as_null = True), nullable=True) # typed back by SETTING_DEFINITIONS, decimal stored as JSON string, empty -> use hardcoded default
    group: Mapped[str] = mapped_column(String(50), index=True, nullable=False) # e.g. evapotranspiration
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
