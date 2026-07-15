import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.simulation import Simulation
from app.modules.simulations.schemas.simulation_create import SimulationCreate

import logging

logger = logging.getLogger(__name__)

class SimulationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_simulation_by_project_uid(self, project_uid: uuid.UUID) -> Simulation | None:
        stmt = (
            select(Simulation)
            .where(Simulation.project_uid == project_uid, Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )
        
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def get_simulation_by_project_and_dataset_uid(self, project_uid: uuid.UUID, dataset_uid: uuid.UUID) -> Simulation | None:
        stmt = (
            select(Simulation)
            .where(Simulation.project_uid == project_uid, Simulation.dataset_uid == dataset_uid, Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )
        
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def create(self, data: SimulationCreate) -> Simulation:
        simulation = Simulation(
            uid = data.uid,
            project_uid = data.project_uid,
            dataset_uid = data.dataset_uid,
            method = data.method,
            status = data.status,
            scheduled_at = data.scheduled_at
        )
        self.db.add(simulation)
        await self.db.commit()
        await self.db.refresh(simulation)
        return simulation