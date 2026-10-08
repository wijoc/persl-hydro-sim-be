import asyncio
from datetime import datetime, timezone
import uuid

from sqlalchemy import select

from app.db.database import async_session
from app.models.basin import Basin
from app.models.dataset import Dataset


def _get_basin_uid_for_year(year: int, basin_uids: list[uuid.UUID]) -> uuid.UUID:
    if len(basin_uids) == 1:
        return basin_uids[0]
    if len(basin_uids) == 2:
        return basin_uids[0] if year <= 2008 else basin_uids[1]
    # Split across 3 basins: 2001-2006 (Basin 1), 2007-2010 (Basin 2), 2011-2015 (Basin 3)
    if year <= 2006:
        return basin_uids[0]
    elif year <= 2010:
        return basin_uids[1]
    return basin_uids[2]


async def seed_datasets() -> None:
    # Insert or update sample datasets across 2-3 basins.
    async with async_session() as session:
        basins = (await session.scalars(select(Basin).order_by(Basin.id))).all()

        if not basins:
            print("Error: No basins found. Please run basin_seeder.py first.")
            return

        basin_uids = [b.uid for b in basins]

        existing_datasets = {
            d.name: d for d in (await session.scalars(select(Dataset))).all()
        }

        datasets_to_insert = []
        datasets_to_update = []

        for year in range(2001, 2016):
            name = f"Sample Dataset {year}"
            target_basin_uid = _get_basin_uid_for_year(year, basin_uids)

            if name in existing_datasets:
                d = existing_datasets[name]
                if d.basin_uid != target_basin_uid:
                    d.basin_uid = target_basin_uid
                    datasets_to_update.append(d)
            else:
                d = Dataset(
                    uid = uuid.uuid7(),
                    basin_uid = target_basin_uid,
                    name = name,
                    et_source_type = "manual",
                    input_resolution = "daily",
                    normalization_mode = "automatic",
                    start_date = datetime(year, 1, 1, tzinfo = timezone.utc),
                    end_date = datetime(year, 12, 31, tzinfo = timezone.utc),
                    status = "valid"
                )
                datasets_to_insert.append(d)

        if datasets_to_insert:
            session.add_all(datasets_to_insert)

        if datasets_to_insert or datasets_to_update:
            await session.commit()
            print(
                f"Datasets seeded successfully ({len(datasets_to_insert)} added, {len(datasets_to_update)} updated)."
            )
        else:
            print("Datasets already exist and are up to date. Skipping seeding.")


if __name__ == "__main__":
    asyncio.run(seed_datasets())
