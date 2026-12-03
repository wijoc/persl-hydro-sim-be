import uuid
import asyncio
from decimal import Decimal

from sqlalchemy import select, func

from app.db.database import async_session

from app.models.basin_soil_type import BasinSoilType


async def seed_soil_types() -> None:
    """Insert sample soil types and related tables if the table is empty."""
    async with async_session() as session:
        soil_type_count = await session.scalar(select(func.count()).select_from(BasinSoilType))
        if soil_type_count == 0:
            soil_types = [
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Clay"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Sand"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Silt"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Loam"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Peat"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Chalk"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Laterite"
                ),
                BasinSoilType(
                    uid = uuid.uuid7(),
                    name = "Alluvial"
                )
            ]

            # Insert Process
            session.add_all(soil_types)
            await session.commit()
            print("Soil types and related tables seeded successfully.")
        else:
            print("Soil types already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_soil_types())
