import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func

from app.models.calibrations import Calibration
from app.modules.projects.schemas.calibration_request import CalibrationCreateRequest

class CalibrationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_calibration(self, project_uid: uuid.UUID, data: CalibrationCreateRequest) -> Calibration:
        calibration_uid = uuid.uuid7()
        name = f"Calibration {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        parameter_change = [
            {"key": "infiltration_coefficient", "value": float(data.infiltration_coefficient)},
            {"key": "runoff_coefficient", "value": float(data.runoff_coefficient)},
            {"key": "soil_moisture_capacity", "value": float(data.soil_moisture_capacity)},
            {"key": "baseflow_factor", "value": float(data.baseflow_factor)},
            {"key": "exposed_surface_factor", "value": float(data.exposed_surface_factor)},
            {"key": "initial_soil_moisture", "value": float(data.initial_soil_moisture)},
            {"key": "initial_groundwater_storage", "value": float(data.initial_groundwater_storage)}
        ]

        calibration = Calibration(
            uid = calibration_uid,
            project_uid = project_uid,
            name = name,
            parameter_change = parameter_change
        )
        self.db.add(calibration)
        await self.db.flush()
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
