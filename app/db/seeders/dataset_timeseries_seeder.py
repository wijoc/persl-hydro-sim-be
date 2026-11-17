import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import uuid

from sqlalchemy import select

from app.db.seeders.access_seeder import default_organization_session
from app.db.seeders.dataset_seeder import SAMPLE_DATASET_PREFIX, COMBINED_DATASETS
from app.models.dataset import Dataset
from app.models.dataset_time_series import DatasetTimeSeries
from app.modules.datasets.schemas.dataset_data import ETSource

DATA_DIR = Path(__file__).resolve().parent / "fixtures" / "timeseries"


def _fixture_targets(datasets: list[Dataset]) -> list[tuple[Dataset, list[int]]]:
    """Fixture years per dataset: a sample dataset by its start year (2001.json), a combined dataset by its year range."""
    targets = []
    for d in datasets:
        if d.name == f"{SAMPLE_DATASET_PREFIX}{d.start_date.year}":
            targets.append((d, [d.start_date.year]))
        elif d.name in COMBINED_DATASETS:
            start_year, end_year = COMBINED_DATASETS[d.name]
            targets.append((d, list(range(start_year, end_year + 1))))
    return sorted(targets, key = lambda t: t[0].start_date)


def _load_fixture_rows(years: list[int]) -> list[tuple[int, list]] | None:
    """(year, row) for every row of the years' fixture files, None when a file is missing."""
    rows = []
    for year in years:
        file_path = DATA_DIR / f"{year}.json"
        if not file_path.exists():
            print(f"Warning: Timeseries data file not found at {file_path}")
            return None
        with open(file_path, "r", encoding = "utf-8") as f:
            rows.extend((year, row) for row in json.load(f))
    return rows


async def seed_dataset_timeseries() -> None:
    """Insert timeseries data from JSON fixtures for datasets if empty."""
    async with default_organization_session() as session:
        datasets = (await session.scalars(select(Dataset))).all()
        if not datasets:
            print("Error: No datasets found. Please run dataset_seeder.py first.")
            return

        existing_ts_dataset_uids = set(
            (await session.scalars(select(DatasetTimeSeries.dataset_uid).distinct())).all()
        )

        now = datetime.now(timezone.utc)
        timeseries: list[DatasetTimeSeries] = []
        datasets_with_missing_evapo: set[uuid.UUID] = set()

        for dataset_target, years in _fixture_targets(datasets):
            if dataset_target.uid in existing_ts_dataset_uids:
                continue

            rows = _load_fixture_rows(years)
            if rows is None:
                print(f"Warning: Skipping {dataset_target.name}")
                continue

            year_has_missing_evapo = False

            for year, row in rows:
                if len(row) == 10 or year == 2001:
                    date_str, period_idx, rainy_days, rainfall, discharge, temp_avg, hum_avg, wind_avg, sun_avg, wind_height = row[:10]
                    evapo = row[10] if len(row) > 10 else None
                    if evapo is None or str(evapo).strip() == "":
                        year_has_missing_evapo = True
                    ts = DatasetTimeSeries(
                        uid = uuid.uuid7(),
                        dataset_uid = dataset_target.uid,
                        date = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo = timezone.utc),
                        period_index = period_idx,
                        rainy_days = rainy_days,
                        rainfall_in_mm = Decimal(rainfall) if rainfall is not None else None,
                        evapotranspiration_in_mm = Decimal(evapo) if evapo is not None and str(evapo).strip() != "" else None,
                        temperature_min = None,
                        temperature_max = None,
                        temperature_avg = Decimal(temp_avg) if temp_avg is not None else None,
                        humidity_percentage_min = None,
                        humidity_percentage_max = None,
                        humidity_percentage_avg = Decimal(hum_avg) if hum_avg is not None else None,
                        wind_speed_min = None,
                        wind_speed_max = None,
                        wind_speed_avg = Decimal(wind_avg) if wind_avg is not None else None,
                        wind_speed_height = Decimal(wind_height) if wind_height is not None else None,
                        pressure_min = None,
                        pressure_max = None,
                        pressure_avg = None,
                        solar_radiation_min = None,
                        solar_radiation_max = None,
                        solar_radiation_avg = None,
                        sunlight_fraction_min = None,
                        sunlight_fraction_max = None,
                        sunlight_fraction_avg = Decimal(sun_avg) if sun_avg is not None else None,
                        sunshine_hours_min = None,
                        sunshine_hours_max = None,
                        sunshine_hours_avg = None,
                        observed_discharge_q = Decimal(discharge) if discharge is not None else None,
                        status = "valid",
                        validated_at = now
                    )
                else:
                    (
                        date_str, period_idx, rainy_days, rainfall, discharge,
                        evapo, t_min, t_max, t_avg, h_min, h_max, h_avg,
                        w_min, w_max, w_avg, p_min, p_max, p_avg,
                        sr_min, sr_max, sr_avg, sf_min, sf_max, sf_avg,
                        sh_min, sh_max, sh_avg, w_height
                    ) = row

                    if evapo is None or str(evapo).strip() == "":
                        year_has_missing_evapo = True

                    ts = DatasetTimeSeries(
                        uid = uuid.uuid7(),
                        dataset_uid = dataset_target.uid,
                        date = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo = timezone.utc),
                        period_index = period_idx,
                        rainy_days = rainy_days,
                        rainfall_in_mm = Decimal(rainfall) if rainfall is not None else None,
                        evapotranspiration_in_mm = Decimal(evapo) if evapo is not None and str(evapo).strip() != "" else None,
                        temperature_min = Decimal(t_min) if t_min is not None else None,
                        temperature_max = Decimal(t_max) if t_max is not None else None,
                        temperature_avg = Decimal(t_avg) if t_avg is not None else None,
                        humidity_percentage_min = Decimal(h_min) if h_min is not None else None,
                        humidity_percentage_max = Decimal(h_max) if h_max is not None else None,
                        humidity_percentage_avg = Decimal(h_avg) if h_avg is not None else None,
                        wind_speed_min = Decimal(w_min) if w_min is not None else None,
                        wind_speed_max = Decimal(w_max) if w_max is not None else None,
                        wind_speed_avg = Decimal(w_avg) if w_avg is not None else None,
                        wind_speed_height = Decimal(w_height) if w_height is not None else None,
                        pressure_min = Decimal(p_min) if p_min is not None else None,
                        pressure_max = Decimal(p_max) if p_max is not None else None,
                        pressure_avg = Decimal(p_avg) if p_avg is not None else None,
                        solar_radiation_min = Decimal(sr_min) if sr_min is not None else None,
                        solar_radiation_max = Decimal(sr_max) if sr_max is not None else None,
                        solar_radiation_avg = Decimal(sr_avg) if sr_avg is not None else None,
                        sunlight_fraction_min = Decimal(sf_min) if sf_min is not None else None,
                        sunlight_fraction_max = Decimal(sf_max) if sf_max is not None else None,
                        sunlight_fraction_avg = Decimal(sf_avg) if sf_avg is not None else None,
                        sunshine_hours_min = Decimal(sh_min) if sh_min is not None else None,
                        sunshine_hours_max = Decimal(sh_max) if sh_max is not None else None,
                        sunshine_hours_avg = Decimal(sh_avg) if sh_avg is not None else None,
                        observed_discharge_q = Decimal(discharge) if discharge is not None else None,
                        status = "valid",
                        validated_at = now
                    )
                timeseries.append(ts)

            if year_has_missing_evapo:
                datasets_with_missing_evapo.add(dataset_target.uid)

        if timeseries:
            # Insert in chunks of 1000 to optimize batch insert performance
            chunk_size = 1000
            for i in range(0, len(timeseries), chunk_size):
                session.add_all(timeseries[i:i + chunk_size])
                await session.flush()

            # Update datasets status to 'valid' so they can be processed
            from sqlalchemy import update
            updated_dataset_uids = list({ts.dataset_uid for ts in timeseries})
            if updated_dataset_uids:
                await session.execute(
                    update(Dataset)
                    .where(Dataset.uid.in_(updated_dataset_uids))
                    .values(status="valid")
                )

            # Update et_source_type to penman-montheit if evapotranspiration data is null or empty
            if datasets_with_missing_evapo:
                await session.execute(
                    update(Dataset)
                    .where(Dataset.uid.in_(datasets_with_missing_evapo))
                    .values(et_source_type = ETSource.PENMAN.value)
                )

            await session.commit()
            print(f"Dataset timeseries seeded successfully with {len(timeseries)} records.")
        else:
            print("Dataset timeseries already exist. Skipping seeding.")


if __name__ == "__main__":
    asyncio.run(seed_dataset_timeseries())
