import uuid
import asyncio
from decimal import Decimal

from sqlalchemy import select, func

from app.db.database import async_session

from app.models.basin_land_usage import BasinLandUsage


async def seed_land_usages() -> None:
    """Insert sample land usages and related tables if the table is empty."""
    async with async_session() as session:
        land_usage_count = await session.scalar(select(func.count()).select_from(BasinLandUsage))
        if land_usage_count == 0:
            land_usages = [
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Urban"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Plantation"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Forest"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Rice Fields"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Secondary Forest"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Water Body"
                ),
                BasinLandUsage(
                    uid = uuid.uuid7(),
                    name = "Open"
                ),
            ]

            # Insert Process
            session.add_all(land_usages)
            await session.commit()
            print("Land usages and related tables seeded successfully.")
        else:
            print("Land usages already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_land_usages())
