from fastapi import status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete

import uuid

from app.models.basin_soil_type import BasinSoilType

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

