import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, func, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class SimulationHistory(Base):
    """One row per finished simulation attempt; a re-run simulation keeps the outcome of every earlier attempt here."""
    __tablename__ = "simulation_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    simulation_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulations.uid", ondelete="CASCADE"), index=True, nullable=False)

    mode: Mapped[str] = mapped_column(String(20), nullable=False) # automatic, manual
    old_status: Mapped[str] = mapped_column(String(50), nullable=False) # simulation status before this attempt
    process_status: Mapped[str] = mapped_column(String(50), nullable=False) # completed, failed, cancelled, interrupted
    comment: Mapped[str | None] = mapped_column(Text, nullable=True) # error message or other info
    system_version: Mapped[str] = mapped_column(String(255), nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
