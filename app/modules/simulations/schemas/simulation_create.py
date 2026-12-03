import uuid
from typing import List
from datetime import datetime
from pydantic import BaseModel, Field
from app.modules.simulations.schemas.simulation_data import SimulationStatus

class SimulationCreate(BaseModel):
    uid: uuid.UUID = Field(default_factory=uuid.uuid7)
    project_uid: uuid.UUID
    calibration_uid: uuid.UUID | None = None
    dataset_uid: uuid.UUID
    name: str = Field(default = "Simulation")
    methods: List[str]
    status: str = Field(default = SimulationStatus.SCHEDULED.value)
    scheduled_at: datetime = Field(default_factory = datetime.utcnow)
    