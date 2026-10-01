from decimal import Decimal
import uuid
from typing import Any, Dict
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, func, ForeignKey, Text, Numeric, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SimulationMetric(Base):
    __tablename__ = "simulation_metrics"
    __table_args__ = (
        UniqueConstraint("simulation_uid", "method", name="uix_simulation_uid_method"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    simulation_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("simulations.uid", ondelete="CASCADE"), index=True, nullable=False)

    method: Mapped[str] = mapped_column(String(50), nullable=False) # one of fj-mock, nreca

    nse: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    rmse: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    pbias: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)
    coefficient_of_determination: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, default=None)