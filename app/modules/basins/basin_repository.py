from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func

import uuid
from app.models.basin import Basin
from app.models.project import Project
from app.modules.basins.schemas import BasinFilter, BasinCreate, BasinUpdate

import logging

logger = logging.getLogger(__name__)


class BasinRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_all(self) -> list[Basin]:
        results = await self.db.executed(select(Basin).order_by(Basin.created_at.desc()))
        return results.scalars().all()

    async def get_by_filter(self, filters: dict) -> list[Basin]:
        # 1. Base statement
        stmt = select(Basin)

        # 2. Filter by status
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status == status)
        
        # 3. Search filter
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        # 4. Dynamic sorting
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column))
        else:
            stmt = stmt.order_by(asc(order_column))
        
        # 5. Apply pagination
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        
        stmt = stmt.offset(offset).limit(limit)
        results = await self.db.execute(stmt)
        return results.scalars().all()


    async def select_basins_with_project_count_by_filter(self, filters: dict) -> list[dict]:
        # 1. Create the subquery for project count
        project_count_subq = (
            select(
                Project.basin_uid,
                func.count().label("total_project")
            )
            .group_by(Project.basin_uid)
            .subquery()
        )

        # 2. Main query joining the Basin model with the subquery
        stmt = (
            select(
                Basin, 
                func.coalesce(project_count_subq.c.total_project, 0).label("project_count")
            )
            .outerjoin(project_count_subq, Basin.uid == project_count_subq.c.basin_uid)
            .where(Basin.deleted_at.is_(None))
        )
        
        # Apply filters
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status == status)
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column))
        else:
            stmt = stmt.order_by(asc(order_column))
        
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        
        stmt = stmt.offset(offset).limit(limit)
        
        result = await self.db.execute(stmt)
        rows = result.all()

        # 3. Format the result into a list of dictionaries,
        # variable `rows` is Basin Object, so we need to remap here
        basins_with_counts = []
        for row in rows:
            # row.Basin gives the model instance, row.project_count gives the count
            basin_dict = row.Basin.__dict__.copy()
            basin_dict.pop('_sa_instance_state', None) # Remove SQLAlchemy internal state
            basin_dict['project_count'] = row.project_count
            basins_with_counts.append(basin_dict)
        return basins_with_counts
        

    # async def get_by_id(self, basin_id: uuid.UUID) -> Basin | None:
    #     return await self.db.get(Basin, basin_id)
