from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func

import uuid
from app.models.basin import Basin
from app.models.basin_polygon import BasinPolygon
from app.models.basin_parameter import BasinParameters as BasinParametersModel
from app.models.basin_soil_type import BasinSoilType
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.project import Project
from app.modules.basins.schemas import BasinFilter
from app.modules.basins.schemas.basin_create import BasinCreateRequest

import logging

logger = logging.getLogger(__name__)


class BasinRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_all(self) -> list[Basin]:
        results = await self.db.executed(select(Basin).order_by(Basin.created_at.desc()))
        return results.scalars().all()

    async def get_by_filter(self, filters: dict) -> list[Basin]:
        # Base statement
        stmt = select(Basin)

        # Filter by status
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status == status)
        
        # Search filter
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        # Dynamic sorting
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column))
        else:
            stmt = stmt.order_by(asc(order_column))
        
        # Apply pagination
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 10)
        
        stmt = stmt.offset(offset).limit(limit)
        results = await self.db.execute(stmt)
        return results.scalars().all()

    async def select_basins_with_project_count_by_filter(self, filters: dict) -> list[dict]:
        # Create the subquery for project count
        project_count_subq = (
            select(
                Project.basin_uid,
                func.count().label("total_project")
            )
            .where(Project.deleted_at.is_(None))
            .group_by(Project.basin_uid)
            .subquery()
        )

        # Main query joining the Basin model with the subquery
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

        # Format the result into a list of dictionaries,
        # variable `rows` is Basin Object, so we need to remap here
        basins_with_counts = []
        for row in rows:
            # row.Basin gives the model instance, row.project_count gives the count
            basin_dict = row.Basin.__dict__.copy()
            basin_dict.pop('_sa_instance_state', None) # Remove SQLAlchemy internal state
            basin_dict['project_count'] = row.project_count
            basins_with_counts.append(basin_dict)
        return basins_with_counts
        
    async def select_basins_option_by_filter(self, filters: dict) -> list[dict]:
        # Main query joining the Basin model with the subquery
        stmt = (
            select(Basin)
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
        
        result = await self.db.execute(stmt)
        basins = result.scalars().all()

        return [
            {k: v for k, v in basin.__dict__.items() if k != "_sa_instance_state"} # Remove SQLAlchemy internal state
            for basin in basins
        ]

    async def get_by_uid(self, basin_uid: uuid.UUID) -> Basin | None:
        result = await self.db.execute(select(Basin).where(Basin.uid == basin_uid))
        return result.scalar_one_or_none()

    async def create_basin(self, data: BasinCreateRequest) -> Basin:
        basin_uid = uuid.uuid7()

        # Insert the main Basin row
        basin = Basin(
            uid=basin_uid,
            name=data.name,
            description=data.description,
            country=data.country,
            region=data.region,
            river_name=data.river_name,
            center_latitude=data.center_latitude,
            center_longitude=data.center_longitude,
            area_in_m2=data.area_in_m2,
            avg_elevation_in_m=data.avg_elevation_in_m,
            slope_percentage=data.slope_percentage,
            status=data.status.value,
        )
        self.db.add(basin)

        # Insert the polygon (all coordinates as a single JSON list)
        polygon = BasinPolygon(
            uid=uuid.uuid7(),
            basin_uid=basin_uid,
            polygon_geojson=[[float(c.latitude), float(c.longitude)] for c in data.polygons],
        )
        self.db.add(polygon)

        # Insert basin parameters
        params = BasinParametersModel(
            uid=uuid.uuid7(),
            basin_uid=basin_uid,
            infiltration_coefficient=data.base_parameters.infiltration_coefficient,
            exposed_surface_factor=data.base_parameters.exposed_surface_factor,
            runoff_coefficient=data.base_parameters.runoff_coefficient,
            soil_moisture_capacity_in_mm=data.base_parameters.soil_moisture_capacity,
            baseflow_factor=data.base_parameters.baseflow_factor,
        )
        self.db.add(params)

        # Insert soil types based on UUID and percentage provided
        for soil_type_input in data.soil_types:
            self.db.add(
                BasinSoilTypeRelation(
                    basin_uid=basin_uid,
                    soil_type_uid=soil_type_input.soil_type_uid,
                    percentage=soil_type_input.percentage,
                )
            )

        # Insert land usages based on UUID and percentage provided
        for land_usage_input in data.land_usages:
            self.db.add(
                BasinLandUsageRelation(
                    basin_uid=basin_uid,
                    land_usage_uid=land_usage_input.land_usage_uid,
                    percentage=land_usage_input.percentage,
                )
            )

        await self.db.flush()   # assign DB-generated IDs without committing
        await self.db.refresh(basin)
        return basin

    async def select_basin_by_id(self, uid: uuid.UUID) -> Basin:
        # Main query joining the Basin model with the subquery
        stmt = (
            select(
                Basin
            )
            .where(Basin.deleted_at.is_(None))
        )

        # Apply filters
        stmt = stmt.where(Basin.uid == uid)
        
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()
        
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Basin not found")
        
        # Format the result into a dictionary
        basin_dict = {k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"}
        return basin_dict