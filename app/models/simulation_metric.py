from decimal import Decimal
import uuid
from typing import Any, Dict
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, func, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SimulationMetric(Base):
    __tablename__ = "simulation_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    simulation_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulations.uid", ondelete="CASCADE"), Index=True, nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    rmse: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=NULL)
    mae: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=NULL)
    nse: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=NULL)
    coefficient_of_determination: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=NULL)