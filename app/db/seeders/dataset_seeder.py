import asyncio
from datetime import datetime, timezone
import uuid

import json
from pathlib import Path
from sqlalchemy import select

from app.db.seeders.access_seeder import default_organization_session
from app.models.basin import Basin
from app.models.dataset import Dataset
from app.modules.datasets.schemas.dataset_data import ETSource

DATA_DIR = Path(__file__).resolve().parent / "fixtures" / "timeseries"

SAMPLE_DATASET_PREFIX = "Sample Dataset "

# Multi-year datasets combined from the yearly fixtures ({year}.json for every year in the range).
# name: (start year, end year). 2011-2015 are left out: their observed discharge (~0.01 m³/s) is from another catchment.
COMBINED_DATASETS: dict[str, tuple[int, int]] = {
    "Sample Dataset 2002-2004": (2002, 2004),
    "Sample Dataset 2001-2010": (2001, 2010),
}


def _get_et_source_type_for_year(year: int) -> str:
    file_path = DATA_DIR / f"{year}.json"
    if file_path.exists():
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                rows = json.load(f)
            has_evapo = any(
                (len(r) > 10 and r[10] is not None and str(r[10]).strip() != "")
                if len(r) == 10 or year == 2001
                else (len(r) > 5 and r[5] is not None and str(r[5]).strip() != "")
                for r in rows
            )
            if not has_evapo:
                return ETSource.PENMAN.value
        except Exception:
            pass
    return ETSource.MANUAL.value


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
    async with default_organization_session() as session:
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
            name = f"{SAMPLE_DATASET_PREFIX}{year}"
            target_basin_uid = _get_basin_uid_for_year(year, basin_uids)
            target_et_source = _get_et_source_type_for_year(year)

            if name in existing_datasets:
                d = existing_datasets[name]
                changed = False
                if d.basin_uid != target_basin_uid:
                    d.basin_uid = target_basin_uid
                    changed = True
                if d.et_source_type != target_et_source:
                    d.et_source_type = target_et_source
                    changed = True
                if changed:
                    datasets_to_update.append(d)
            else:
                d = Dataset(
                    uid = uuid.uuid7(),
                    basin_uid = target_basin_uid,
                    name = name,
                    et_source_type = target_et_source,
                    input_resolution = "daily",
                    normalization_mode = "automatic",
                    start_date = datetime(year, 1, 1, tzinfo = timezone.utc),
                    end_date = datetime(year, 12, 31, tzinfo = timezone.utc),
                    status = "draft"
                )
                datasets_to_insert.append(d)

        # Combined datasets: first basin, daily input; rows come from dataset_timeseries_seeder.
        # ET source follows the fixtures: Penman-Monteith when any year has no ET column (2001)
        for name, (start_year, end_year) in COMBINED_DATASETS.items():
            if name in existing_datasets:
                continue
            datasets_to_insert.append(Dataset(
                uid = uuid.uuid7(),
                basin_uid = basin_uids[0],
                name = name,
                et_source_type = (
                    ETSource.PENMAN.value
                    if any(_get_et_source_type_for_year(year) == ETSource.PENMAN.value for year in range(start_year, end_year + 1))
                    else ETSource.MANUAL.value
                ),
                input_resolution = "daily",
                normalization_mode = "automatic",
                start_date = datetime(start_year, 1, 1, tzinfo = timezone.utc),
                end_date = datetime(end_year, 12, 31, tzinfo = timezone.utc),
                status = "draft"
            ))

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
