from fastapi import status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete

import uuid

from app.models.basin_soil_type import BasinSoilType
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin import Basin

import logging

logger = logging.getLogger(__name__)


# Personal Notes : 
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class SoilTypeRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def select_all_soil_types(self) -> list[BasinSoilType]:
        query = select(BasinSoilType).order_by(asc(BasinSoilType.created_at))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def select_soil_types_with_project_count_by_filter(self, filters: dict) -> list[dict]:
        stmt = select(BasinSoilType).where(BasinSoilType.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinSoilType.name.ilike(f"%{search}%"))
            
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        order_column = getattr(BasinSoilType, order_by, BasinSoilType.created_at)
        
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(BasinSoilType.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(BasinSoilType.uid))
            
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        stmt = stmt.offset(offset).limit(limit)
        
        result = await self.db.execute(stmt)
        rows = result.scalars().all()
        
        # Soil types don't have project counts in this schema, so we just mock it for compatibility
        return [
            {**{k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"}, "project_count": 0}
            for row in rows
        ]

    async def count_soil_types_by_filter(self, filters: dict) -> int:
        stmt = select(func.count(BasinSoilType.uid)).where(BasinSoilType.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinSoilType.name.ilike(f"%{search}%"))
            
        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def select_soil_types_option_by_filter(self, filters: dict) -> list[dict]:
        stmt = select(BasinSoilType).where(BasinSoilType.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinSoilType.name.ilike(f"%{search}%"))
            
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        order_column = getattr(BasinSoilType, order_by, BasinSoilType.created_at)
        
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(BasinSoilType.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(BasinSoilType.uid))
            
        result = await self.db.execute(stmt)
        rows = result.scalars().all()
        
        return [
            {k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"}
            for row in rows
        ]

    async def get_soil_type_by_uid(self, uid: uuid.UUID) -> BasinSoilType | None:
        stmt = select(BasinSoilType).where(BasinSoilType.uid == uid, BasinSoilType.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_soil_type(self, name: str) -> BasinSoilType:
        soil_type = BasinSoilType(
            uid = uuid.uuid7(),
            name = name,
        )
        self.db.add(soil_type)

        await self.db.flush()   # assign DB-generated values without committing
        await self.db.refresh(soil_type)
        return soil_type

    async def update_soil_type(self, uid: uuid.UUID, name: str) -> BasinSoilType:
        stmt = (
            update(BasinSoilType)
            .where(BasinSoilType.uid == uid, BasinSoilType.deleted_at.is_(None))
            .values(name = name)
        )
        await self.db.execute(stmt)

        return await self.get_soil_type_by_uid(uid)

    async def soft_delete_soil_type(self, uid: uuid.UUID) -> bool:
        stmt = (
            update(BasinSoilType)
            .where(BasinSoilType.uid == uid, BasinSoilType.deleted_at.is_(None))
            .values(deleted_at = func.now())
        )
        result = await self.db.execute(stmt)
        return result.rowcount > 0

    async def count_basins_using_soil_type(self, uid: uuid.UUID) -> int:
        # Only count basins that are not deleted
        stmt = (
            select(func.count(BasinSoilTypeRelation.id))
            .join(Basin, Basin.uid == BasinSoilTypeRelation.basin_uid)
            .where(BasinSoilTypeRelation.soil_type_uid == uid, Basin.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one()
