import uuid
import asyncio
from datetime import datetime, timezone
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.dataset import Dataset
from app.models.basin import Basin

async def seed_datasets() -> None:
    """Insert sample datasets if the table is empty."""
    async with async_session() as session:
        dataset_count = await session.scalar(select(func.count()).select_from(Dataset))
        if dataset_count == 0:
            basin = (await session.scalars(select(Basin).limit(1))).first()

            if not basin:
                print("Error: No basins found. Please run basin_seeder.py first.")
                return

            datasets = [
                Dataset(
                    uid = uuid.uuid7(),
                    basin_uid = basin.uid,
                    name = "Citarum Real Climatology Data 2001",
                    et_source_type = "manual",
                    input_resolution = "daily",
                    normalization_mode = "automatic",
                    start_date = datetime(2001, 1, 1, tzinfo = timezone.utc),
                    end_date = datetime(2001, 12, 31, tzinfo = timezone.utc),
                    status = "valid"
                )
            ]

            session.add_all(datasets)
            await session.commit()
            print("Datasets seeded successfully.")
        else:
            print("Datasets already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_datasets())
