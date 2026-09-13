import asyncio

from app.db.seeders.soil_type_seeder import seed_soil_types
from app.db.seeders.land_usage_seeder import seed_land_usages
from app.db.seeders.basin_seeder import seed_basins
from app.db.seeders.dataset_seeder import seed_datasets
from app.db.seeders.dataset_timeseries_seeder import seed_dataset_timeseries
from app.db.seeders.project_seeder import seed_projects


async def main() -> None:
    print("Starting master seeder execution...")
    
    print("\n--- 1/5: Running soil_type_seeder ---")
    await seed_soil_types()
    
    print("\n--- 2/5: Running land_usage_seeder ---")
    await seed_land_usages()
    
    print("\n--- 3/5: Running basin_seeder ---")
    await seed_basins()
    
    print("\n--- 4/5: Running dataset_seeder ---")
    await seed_datasets()
    
    print("\n--- 5/6: Running dataset_timeseries_seeder ---")
    await seed_dataset_timeseries()
    
    print("\n--- 6/6: Running project_seeder ---")
    await seed_projects()
    
    print("\nAll specified seeders executed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
