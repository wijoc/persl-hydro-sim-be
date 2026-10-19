import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func

from app.models.calibration import Calibration
from app.modules.projects.schemas.project_data import ProjectStatus

class CalibrationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_calibration(self, project_uid: uuid.UUID, parameter_change: list[dict]) -> Calibration:
        calibration_uid = uuid.uuid7()
        name = f"Calibration {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

        calibration = Calibration(
            uid = calibration_uid,
            project_uid = project_uid,
            name = name,
            parameter_change = parameter_change,
            # Picked up by the automatic simulation scheduler
            status = ProjectStatus.READY.value
        )
        self.db.add(calibration)
        await self.db.flush()
        await self.db.refresh(calibration)
        
        return calibration

    async def get_by_uid(self, calibration_uid: uuid.UUID) -> Calibration | None:
        stmt = select(Calibration).where(Calibration.uid == calibration_uid, Calibration.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def select_calibrations_by_status(self, status: str) -> list[Calibration]:
        stmt = (
            select(Calibration)
            .where(Calibration.status == status, Calibration.deleted_at.is_(None))
            .order_by(Calibration.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update(self, calibration_uid: uuid.UUID, **kwargs) -> Calibration | None:
        calibration = await self.get_by_uid(calibration_uid)
        if not calibration:
            return None

        for key, value in kwargs.items():
            if hasattr(calibration, key):
                setattr(calibration, key, value.value if key == "status" and hasattr(value, "value") else value)

        await self.db.commit()
        await self.db.refresh(calibration)
        return calibration

    async def get_calibrations_by_project_uid(self, project_uid: uuid.UUID, filters: dict) -> list[Calibration]:
        stmt = select(Calibration).where(Calibration.project_uid == project_uid)
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Calibration.name.ilike(f"%{search}%"))
            
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "desc")
        
        order_column = getattr(Calibration, order_by, Calibration.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column))
        else:
            stmt = stmt.order_by(asc(order_column))
            
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        
        stmt = stmt.offset(offset).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count_calibrations_by_project_uid(self, project_uid: uuid.UUID, filters: dict) -> int:
        stmt = select(func.count(Calibration.id)).where(Calibration.project_uid == project_uid)
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Calibration.name.ilike(f"%{search}%"))
            
        result = await self.db.execute(stmt)
        return result.scalar_one()
