import uuid
import asyncio
from decimal import Decimal
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.basin import Basin
from app.models.basin_polygon import BasinPolygon
from app.models.basin_parameter import BasinParameters
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin_land_usage import BasinLandUsage
from app.models.basin_soil_type import BasinSoilType

async def seed_basins() -> None:
    """Insert sample basins and related tables if the table is empty."""
    async with async_session() as session:
        basin_count = await session.scalar(select(func.count()).select_from(Basin))
        if basin_count == 0:
            # Basin Data
            basin_uid = uuid.uuid7()
            basin = Basin(
                uid=basin_uid,
                name="Basin 1",
                description="This is a dummy basin.",
                country="ID",
                region="DKI Jakarta",
                river_name="Kali Ciliwung",
                river_length=Decimal("130000.00"), # river length in m
                center_latitude=Decimal("-6.2088"),
                center_longitude=Decimal("106.8456"),
                area_in_m2=Decimal("1000000.00"),
                avg_elevation_in_m=Decimal("50.00"),
                slope_percentage=Decimal("5.00"),
                status="active"
            )

            # Basin Polygon
            basin_polygon = BasinPolygon(
                uid=uuid.uuid7(),
                basin_uid=basin_uid,
                polygon_geojson=[
                    [106.8456, -6.2088],
                    [106.8457, -6.2088],
                    [106.8457, -6.2089],
                    [106.8456, -6.2089],
                    [106.8456, -6.2088]
                ]
            )

            # Basin Parameter
            basin_parameter = BasinParameters(
                uid=uuid.uuid7(),
                basin_uid=basin_uid,
                soil_moisture_capacity_in_mm=Decimal("78.20"),
                infiltration_coefficient=Decimal("0.50"),
                exposed_surface_factor=Decimal("0.80"),
                runoff_coefficient=Decimal("0.70"),
                baseflow_factor=Decimal("0.60")
            )

            # Fetch existing land usages and soil types
            land_usages = (await session.scalars(select(BasinLandUsage).limit(3))).all()
            soil_types = (await session.scalars(select(BasinSoilType).limit(2))).all()

            if len(land_usages) < 3 or len(soil_types) < 2:
                print("Error: Not enough land usages or soil types found. Please run their seeders first.")
                return

            # basin land use distribution
            basin_land_usage_distribution = [
                BasinLandUsageRelation(
                    basin_uid=basin_uid,
                    land_usage_uid=land_usages[0].uid,
                    percentage=Decimal("20.00")
                ),
                BasinLandUsageRelation(
                    basin_uid=basin_uid,
                    land_usage_uid=land_usages[1].uid,
                    percentage=Decimal("70.00")
                ),
                BasinLandUsageRelation(
                    basin_uid=basin_uid,
                    land_usage_uid=land_usages[2].uid,
                    percentage=Decimal("10.00")
                )
            ]

            # basin soil type distribution
            basin_soil_type_distribution = [
                BasinSoilTypeRelation(
                    basin_uid=basin_uid,
                    soil_type_uid=soil_types[0].uid,
                    percentage=Decimal("20.00")
                ),
                BasinSoilTypeRelation(
                    basin_uid=basin_uid,
                    soil_type_uid=soil_types[1].uid,
                    percentage=Decimal("10.00")
                )
            ]

            # Insert Process
            session.add(basin)
            session.add(basin_polygon)
            session.add(basin_parameter)
            session.add_all(basin_land_usage_distribution)
            session.add_all(basin_soil_type_distribution)
            await session.commit()
            print("Basins and related tables seeded successfully.")
        else:
            print("Basins already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_basins())
