import uuid
import asyncio
from decimal import Decimal

from sqlalchemy import select, func

from app.db.database import async_session

from app.models.basin_infiltration_coefficient_matrix import BasinInfiltrationCoefficientMatrix
from app.models.basin_soil_type import BasinSoilType
from app.models.basin_land_usage import BasinLandUsage


def get_infiltration_coefficient(land_name: str, soil_name: str) -> Decimal:
    soil_lower = soil_name.lower()
    if "sand" in soil_lower or "chalk" in soil_lower:
        col = 0  # Group A
    elif "loam" in soil_lower or "silt" in soil_lower:
        col = 1  # Group B
    elif "alluvial" in soil_lower or "laterite" in soil_lower:
        col = 2  # Group C
    elif "clay" in soil_lower or "peat" in soil_lower:
        col = 3  # Group D
    else:
        col = 1  # Default to Group B

    land_lower = land_name.lower()
    if "forest" in land_lower:
        row = [0.90, 0.80, 0.70, 0.60]
    elif "plantation" in land_lower or "agriculture" in land_lower:
        row = [0.75, 0.65, 0.55, 0.45]
    elif "rice" in land_lower:
        row = [0.20, 0.15, 0.10, 0.05]
    elif "open" in land_lower or "bare" in land_lower:
        row = [0.45, 0.35, 0.25, 0.15]
    elif "urban" in land_lower or "settlement" in land_lower:
        row = [0.15, 0.10, 0.05, 0.02]
    elif "water" in land_lower or "water body" in land_lower:
        row = [0.00, 0.00, 0.00, 0.00]
    elif "mining" in land_lower or "rock" in land_lower:
        row = [0.10, 0.08, 0.04, 0.01]
    else:
        row = [0.00, 0.00, 0.00, 0.00]  # Default

    return Decimal(str(row[col]))


async def seed_infiltration_coefficient_matrix() -> None:
    """Insert sample soil types and related tables if the table is empty."""
    async with async_session() as session:
        soil_type_count = await session.scalar(select(func.count()).select_from(BasinInfiltrationCoefficientMatrix))
        if soil_type_count == 0:

            # Fetch all existing land usages and soil types
            land_usages = (await session.scalars(select(BasinLandUsage))).all()
            soil_types = (await session.scalars(select(BasinSoilType))).all()
            
            matrices = []
            for soil in soil_types:
                for land in land_usages:
                    matrices.append(
                        BasinInfiltrationCoefficientMatrix(
                            soil_type_uid = soil.uid,
                            land_usage_uid = land.uid,
                            infiltration_coefficient = get_infiltration_coefficient(land.name, soil.name)
                        )
                    )

            # Insert Process
            session.add_all(matrices)
            await session.commit()
            print("Infiltration coefficient matrices seeded successfully.")
        else:
            print("Infiltration coefficient matrices already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_infiltration_coefficient_matrix())
