from fastapi import status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete

import uuid

from app.models.basin_land_usage import BasinLandUsage
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.basin import Basin

import logging

logger = logging.getLogger(__name__)


# Personal Notes : 
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class LandUsageRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def select_all_land_usages(self) -> list[BasinLandUsage]:
        query = select(BasinLandUsage).order_by(asc(BasinLandUsage.created_at))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def select_land_usages_with_project_count_by_filter(self, filters: dict) -> list[dict]:
        stmt = select(BasinLandUsage).where(BasinLandUsage.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinLandUsage.name.ilike(f"%{search}%"))
            
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        order_column = getattr(BasinLandUsage, order_by, BasinLandUsage.created_at)
        
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(BasinLandUsage.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(BasinLandUsage.uid))
            
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        stmt = stmt.offset(offset).limit(limit)
        
        result = await self.db.execute(stmt)
        rows = result.scalars().all()
        
        # Land usages don't have project counts in this schema, so we just mock it for compatibility
        return [
            {**{k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"}, "project_count": 0}
            for row in rows
        ]

    async def count_land_usages_by_filter(self, filters: dict) -> int:
        stmt = select(func.count(BasinLandUsage.uid)).where(BasinLandUsage.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinLandUsage.name.ilike(f"%{search}%"))
            
        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def select_land_usages_option_by_filter(self, filters: dict) -> list[dict]:
        stmt = select(BasinLandUsage).where(BasinLandUsage.deleted_at.is_(None))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(BasinLandUsage.name.ilike(f"%{search}%"))
            
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        order_column = getattr(BasinLandUsage, order_by, BasinLandUsage.created_at)
        
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(BasinLandUsage.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(BasinLandUsage.uid))
            
        result = await self.db.execute(stmt)
        rows = result.scalars().all()
        
        return [
            {k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"}
            for row in rows
        ]

    async def get_land_usage_by_uid(self, uid: uuid.UUID) -> BasinLandUsage | None:
        stmt = select(BasinLandUsage).where(BasinLandUsage.uid == uid, BasinLandUsage.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_land_usage(self, name: str) -> BasinLandUsage:
        land_usage = BasinLandUsage(
            uid = uuid.uuid7(),
            name = name,
        )
        self.db.add(land_usage)

        await self.db.flush()   # assign DB-generated values without committing
        await self.db.refresh(land_usage)
        return land_usage

    async def update_land_usage(self, uid: uuid.UUID, name: str) -> BasinLandUsage:
        stmt = (
            update(BasinLandUsage)
            .where(BasinLandUsage.uid == uid, BasinLandUsage.deleted_at.is_(None))
            .values(name = name)
        )
        await self.db.execute(stmt)

        return await self.get_land_usage_by_uid(uid)

    async def soft_delete_land_usage(self, uid: uuid.UUID) -> bool:
        stmt = (
            update(BasinLandUsage)
            .where(BasinLandUsage.uid == uid, BasinLandUsage.deleted_at.is_(None))
            .values(deleted_at = func.now())
        )
        result = await self.db.execute(stmt)
        return result.rowcount > 0

    async def count_basins_using_land_usage(self, uid: uuid.UUID) -> int:
        # Only count basins that are not deleted
        stmt = (
            select(func.count(BasinLandUsageRelation.id))
            .join(Basin, Basin.uid == BasinLandUsageRelation.basin_uid)
            .where(BasinLandUsageRelation.land_usage_uid == uid, Basin.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one()
