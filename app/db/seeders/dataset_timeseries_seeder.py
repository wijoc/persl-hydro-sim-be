import uuid
import asyncio
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.dataset import Dataset
from app.models.dataset_time_series import DatasetTimeSeries

async def seed_dataset_timeseries() -> None:
    """Insert realistic sample timeseries for datasets if empty."""
    async with async_session() as session:
        ts_count = await session.scalar(select(func.count()).select_from(DatasetTimeSeries))
        if ts_count == 0:
            dataset = (await session.scalars(select(Dataset).limit(1))).first()

            if not dataset:
                print("Error: No datasets found. Please run dataset_seeder.py first.")
                return

            timeseries = []
            current_date = dataset.start_date
            end_date = dataset.end_date
            
            periode_index = 1
            
            # Simulated realistic Indonesian climate data
            # Nov-April is rainy season, May-Oct is dry season
            while current_date <= end_date:
                month = current_date.month
                
                # Season logic
                is_rainy_season = month in [11, 12, 1, 2, 3, 4]
                
                # Rainfall chance and amount
                rain_chance = 0.7 if is_rainy_season else 0.2
                is_raining = random.random() < rain_chance
                rainfall = round(random.uniform(2.0, 50.0), 2) if is_raining else 0.0
                rainy_days = 1 if is_raining else 0
                
                # Temperature (Tropics: fairly constant)
                t_min = round(random.uniform(23.0, 25.0), 2)
                t_max = round(random.uniform(30.0, 33.0), 2)
                if is_raining:
                    t_max -= random.uniform(1.0, 2.0) # cooler when raining
                t_avg = round((t_min + t_max) / 2, 2)
                
                # Humidity
                h_min = round(random.uniform(60.0, 70.0), 2)
                h_max = round(random.uniform(90.0, 100.0), 2)
                if is_raining:
                    h_min += random.uniform(10.0, 15.0)
                h_avg = round((h_min + h_max) / 2, 2)
                
                # Evapotranspiration
                et = round(random.uniform(3.0, 5.0) - (0.5 if is_raining else 0), 2)
                
                # Wind
                w_min = round(random.uniform(0.5, 1.5), 2)
                w_max = round(random.uniform(3.0, 6.0), 2)
                w_avg = round((w_min + w_max) / 2, 2)
                
                # Pressure
                p_min = round(random.uniform(1005.0, 1008.0), 2)
                p_max = round(random.uniform(1010.0, 1013.0), 2)
                p_avg = round((p_min + p_max) / 2, 2)
                
                # Solar radiation
                sr_avg = round(random.uniform(15.0, 20.0) if not is_raining else random.uniform(10.0, 15.0), 2)
                sr_min = round(sr_avg - 5.0, 2)
                sr_max = round(sr_avg + 5.0, 2)
                
                # Discharge (just random baseflow + runoff spike if raining)
                discharge = round(random.uniform(5.0, 15.0) + (rainfall * random.uniform(0.5, 1.5)), 2)

                ts = DatasetTimeSeries(
                    uid = uuid.uuid7(),
                    dataset_uid = dataset.uid,
                    date = current_date,
                    periode_index = periode_index,
                    rainy_days = rainy_days,
                    rainfall_in_mm = Decimal(str(rainfall)),
                    evapotranspiration_in_mm = Decimal(str(et)),
                    temperature_min = Decimal(str(t_min)),
                    temperature_max = Decimal(str(t_max)),
                    temperature_avg = Decimal(str(t_avg)),
                    humidity_percentage_min = Decimal(str(h_min)),
                    humidity_percentage_max = Decimal(str(h_max)),
                    humidity_percentage_avg = Decimal(str(h_avg)),
                    wind_speed_min = Decimal(str(w_min)),
                    wind_speed_max = Decimal(str(w_max)),
                    wind_speed_avg = Decimal(str(w_avg)),
                    pressure_min = Decimal(str(p_min)),
                    pressure_max = Decimal(str(p_max)),
                    pressure_avg = Decimal(str(p_avg)),
                    solar_radiation_min = Decimal(str(sr_min)),
                    solar_radiation_max = Decimal(str(sr_max)),
                    solar_radiation_avg = Decimal(str(sr_avg)),
                    observed_discharge_q = Decimal(str(discharge)),
                    status = "valid",
                    validated_at = datetime.now(timezone.utc)
                )
                timeseries.append(ts)
                
                current_date += timedelta(days = 1)
                periode_index += 1

            # Batch insert to avoid huge single transaction if it was longer
            session.add_all(timeseries)
            await session.commit()
            print(f"Dataset timeseries seeded successfully with {len(timeseries)} records.")
        else:
            print("Dataset timeseries already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_dataset_timeseries())
