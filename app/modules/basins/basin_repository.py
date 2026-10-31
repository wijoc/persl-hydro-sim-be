from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete

import uuid

from app.models.basin import Basin
from app.models.basin_polygon import BasinPolygon
from app.models.basin_parameter import BasinParameters
from app.models.basin_soil_type import BasinSoilType
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.basin_land_usage import BasinLandUsage

from app.modules.basins.schemas.basin_create import BasinCreateRequest
from app.modules.basins.schemas import BasinUpdateRequest
from app.modules.basins.schemas.basin_data import BasinStatus
from app.shared.schemas.hydrology_data import ET_PARAMETER_KEYS

from app.models.project import Project

import logging

logger = logging.getLogger(__name__)


# Personal Notes : 
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class BasinRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def select_all(self) -> list[Basin]:
        results = await self.db.executed(select(Basin).order_by(Basin.created_at.desc()))
        return results.scalars().all()

    async def select_by_filter(self, filters: dict) -> list[Basin]:
        # Base statement
        stmt = select(Basin)

        # Filter by status
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status.in_(status))
        
        # Search filter
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        # Dynamic sorting
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Basin.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Basin.uid))
        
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
            stmt = stmt.where(Basin.status.in_(status))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Basin.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Basin.uid))
        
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

    async def count_basins_by_filter(self, filters: dict) -> int:
        stmt = select(func.count(Basin.uid)).where(Basin.deleted_at.is_(None))
        
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status.in_(status))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
            
        result = await self.db.execute(stmt)
        return result.scalar_one()
        
    async def select_basins_option_by_filter(self, filters: dict) -> list[dict]:
        # Main query joining the Basin model with the subquery
        stmt = (
            select(Basin)
            .where(Basin.deleted_at.is_(None))
        )
        
        # Apply filters
        status = filters.get("status")
        if status:
            stmt = stmt.where(Basin.status.in_(status))
        
        search = filters.get("search")
        if search:
            stmt = stmt.where(Basin.name.ilike(f"%{search}%"))
        
        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        
        order_column = getattr(Basin, order_by, Basin.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Basin.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Basin.uid))
        
        result = await self.db.execute(stmt)
        basins = result.scalars().all()

        return [
            {k: v for k, v in basin.__dict__.items() if k != "_sa_instance_state"} # Remove SQLAlchemy internal state
            for basin in basins
        ]

    async def get_by_uid(self, basin_uid: uuid.UUID) -> Basin | None:
        stmt = select(Basin).where(Basin.uid == basin_uid, Basin.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_basin_with_detail_by_uid(self, basin_uid: uuid.UUID) -> dict | None:
        # Get Basin
        stmt = select(Basin).where(Basin.uid == basin_uid, Basin.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        basin = result.scalar_one_or_none()
        
        if not basin:
            return None
            
        basin_dict = {k: v for k, v in basin.__dict__.items() if k != "_sa_instance_state"}
        
        # Format center_coordinate
        basin_dict['center_coordinate'] = {
            "center_latitude": basin.center_latitude,
            "center_longitude": basin.center_longitude,
        }

        # Get Parameters
        params_stmt = select(BasinParameters).where(BasinParameters.basin_uid == basin_uid)
        params_result = await self.db.execute(params_stmt)
        params = params_result.scalar_one_or_none()
        if params:
            basin_dict['parameters'] = {k: v for k, v in params.__dict__.items() if k != "_sa_instance_state"}
        else:
            basin_dict['parameters'] = None

        # Get Polygons
        polygon_stmt = select(BasinPolygon).where(BasinPolygon.basin_uid == basin_uid)
        polygon_result = await self.db.execute(polygon_stmt)
        polygon = polygon_result.scalar_one_or_none()
        if polygon and polygon.polygon_geojson:
            basin_dict['polygons'] = [
                {"latitude": p[0], "longitude": p[1]} for p in polygon.polygon_geojson
            ]
        else:
            basin_dict['polygons'] = []

        # Get Soil Types
        soil_stmt = (
            select(BasinSoilType.uid, BasinSoilType.name, BasinSoilTypeRelation.percentage)
            .join(BasinSoilTypeRelation, BasinSoilType.uid == BasinSoilTypeRelation.soil_type_uid)
            .where(BasinSoilTypeRelation.basin_uid == basin_uid)
        )
        soil_result = await self.db.execute(soil_stmt)
        basin_dict['soil_types'] = [{"uid": row.uid, "name": row.name, "percentage": row.percentage} for row in soil_result.all()]

        # Get Land Usages
        land_stmt = (
            select(BasinLandUsage.uid, BasinLandUsage.name, BasinLandUsageRelation.percentage)
            .join(BasinLandUsageRelation, BasinLandUsage.uid == BasinLandUsageRelation.land_usage_uid)
            .where(BasinLandUsageRelation.basin_uid == basin_uid)
        )
        land_result = await self.db.execute(land_stmt)
        basin_dict['land_usages'] = [{"uid": row.uid, "name": row.name, "percentage": row.percentage} for row in land_result.all()]

        return basin_dict

    async def create_basin(self, data: BasinCreateRequest) -> Basin:
        basin_uid = uuid.uuid7()

        # Insert the main Basin row
        basin = Basin(
            uid = basin_uid,
            name = data.name,
            description = data.description,
            country = data.country,
            region = data.region,
            river_name = data.river_name,
            river_length = data.river_length,
            center_latitude = data.center_latitude,
            center_longitude = data.center_longitude,
            area_in_m2 = data.area,
            avg_elevation_in_m = data.avg_elevation,
            slope_percentage = data.slope_percentage,
            status = data.status.value,
        )
        self.db.add(basin)

        # Insert the polygon (all coordinates as a single JSON list)
        polygon = BasinPolygon(
            uid = uuid.uuid7(),
            basin_uid = basin_uid,
            polygon_geojson = [[str(c.latitude), str(c.longitude)] for c in data.polygons],
        )
        self.db.add(polygon)

        # Insert basin parameters
        params = BasinParameters(
            uid = uuid.uuid7(),
            basin_uid = basin_uid,
            infiltration_coefficient = data.base_parameters.infiltration_coefficient,
            exposed_surface_factor = data.base_parameters.exposed_surface_factor,
            runoff_coefficient = data.base_parameters.runoff_coefficient,
            soil_moisture_capacity_in_mm = data.base_parameters.soil_moisture_capacity,
            baseflow_factor = data.base_parameters.baseflow_factor,
            # ET constants are optional, empty -> fallback to settings
            **{key: getattr(data.base_parameters, key) for key in ET_PARAMETER_KEYS},
        )
        self.db.add(params)

        # Insert soil types based on UUID and percentage provided
        for soil_type_input in data.soil_types:
            self.db.add(
                BasinSoilTypeRelation(
                    basin_uid = basin_uid,
                    soil_type_uid = soil_type_input.uid,
                    percentage = soil_type_input.percentage,
                )
            )

        # Insert land usages based on UUID and percentage provided
        for land_usage_input in data.land_usages:
            self.db.add(
                BasinLandUsageRelation(
                    basin_uid = basin_uid,
                    land_usage_uid = land_usage_input.uid,
                    percentage = land_usage_input.percentage,
                )
            )

        await self.db.flush()   # assign DB-generated IDs without committing
        await self.db.refresh(basin)
        return basin

    async def update_basin(self, basin_uid: uuid.UUID, data: BasinUpdateRequest) -> Basin:
        # Update main Basin row
        stmt = (
            update(Basin)
            .where(Basin.uid == basin_uid)
            .values(
                name = data.name,
                description = data.description,
                country = data.country,
                region = data.region,
                river_name = data.river_name,
                river_length = data.river_length,
                center_latitude = data.center_latitude,
                center_longitude = data.center_longitude,
                area_in_m2 = data.area,
                avg_elevation_in_m = data.avg_elevation,
                slope_percentage = data.slope_percentage,
                status = data.status.value,
            )
        )
        await self.db.execute(stmt)

        # Delete and recreate polygon
        await self.db.execute(delete(BasinPolygon).where(BasinPolygon.basin_uid == basin_uid))
        polygon = BasinPolygon(
            uid = uuid.uuid7(),
            basin_uid = basin_uid,
            polygon_geojson = [[str(c.latitude), str(c.longitude)] for c in data.polygons],
        )
        self.db.add(polygon)

        # Update basin parameters
        await self.db.execute(
            update(BasinParameters)
            .where(BasinParameters.basin_uid == basin_uid)
            .values(
                infiltration_coefficient = data.base_parameters.infiltration_coefficient,
                exposed_surface_factor = data.base_parameters.exposed_surface_factor,
                runoff_coefficient = data.base_parameters.runoff_coefficient,
                soil_moisture_capacity_in_mm = data.base_parameters.soil_moisture_capacity,
                baseflow_factor = data.base_parameters.baseflow_factor,
                # ET constants are optional, empty -> fallback to settings
                **{key: getattr(data.base_parameters, key) for key in ET_PARAMETER_KEYS},
            )
        )

        # Delete and recreate soil types
        await self.db.execute(delete(BasinSoilTypeRelation).where(BasinSoilTypeRelation.basin_uid == basin_uid))
        for soil_type_input in data.soil_types:
            self.db.add(
                BasinSoilTypeRelation(
                    basin_uid = basin_uid,
                    soil_type_uid = soil_type_input.uid,
                    percentage = soil_type_input.percentage,
                )
            )

        # Delete and recreate land usages
        await self.db.execute(delete(BasinLandUsageRelation).where(BasinLandUsageRelation.basin_uid == basin_uid))
        for land_usage_input in data.land_usages:
            self.db.add(
                BasinLandUsageRelation(
                    basin_uid = basin_uid,
                    land_usage_uid = land_usage_input.uid,
                    percentage = land_usage_input.percentage,
                )
            )

        await self.db.flush()
        
        # Get the updated basin to return
        result = await self.db.execute(select(Basin).where(Basin.uid == basin_uid))
        basin = result.scalar_one()
        return basin

    async def soft_delete_basin(self, basin_uid: uuid.UUID) -> bool:
        stmt = (
            update(Basin)
            .where(Basin.uid == basin_uid, Basin.deleted_at.is_(None))
            .values(deleted_at=func.now())
        )
        result = await self.db.execute(stmt)
        return result.rowcount > 0

    async def get_basin_summary(self) -> dict:
        has_project = (
            select(Project.uid)
            .where(Project.basin_uid == Basin.uid, Project.deleted_at.is_(None))
            .exists()
        )
        stmt = (
            select(
                func.count(Basin.uid).label("total_basin"),
                func.count(Basin.uid).filter(Basin.status == BasinStatus.active.value).label("total_active"),
                func.count(Basin.uid).filter(Basin.status != BasinStatus.active.value).label("total_inactive"),
                func.count(Basin.uid).filter(has_project).label("total_basin_with_project"),
            )
            .where(Basin.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return dict(result.one()._mapping)
