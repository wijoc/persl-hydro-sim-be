import asyncio

from app.db.seeders.access_seeder import seed_access
from app.db.seeders.user_seeder import seed_users
from app.db.seeders.setting_seeder import seed_settings
from app.db.seeders.soil_type_seeder import seed_soil_types
from app.db.seeders.land_usage_seeder import seed_land_usages
from app.db.seeders.infiltration_suggestion_seeder import seed_infiltration_coefficient_matrix
from app.db.seeders.basin_seeder import seed_basins
from app.db.seeders.dataset_seeder import seed_datasets
from app.db.seeders.dataset_timeseries_seeder import seed_dataset_timeseries
from app.db.seeders.project_seeder import seed_projects
from app.db.seeders.project_simulation_seeder import seed_project_simulations


async def main() -> None:
    print("Starting master seeder execution...")

    # Must run before any seeder that writes basins / datasets / projects (they belong to Demo Organization)
    print("\n--- 0/9: Running access_seeder ---")
    await seed_access()

    # Development accounts (APP_ENV=dev only)
    print("\n--- 0/9: Running user_seeder ---")
    await seed_users()

    print("\n--- 1/9: Running setting_seeder ---")
    await seed_settings()

    print("\n--- 2/9: Running soil_type_seeder ---")
    await seed_soil_types()

    print("\n--- 3/9: Running land_usage_seeder ---")
    await seed_land_usages()

    print("\n--- 4/9: Running infiltration_coefficient_matrix ---")
    await seed_infiltration_coefficient_matrix()

    print("\n--- 5/9: Running basin_seeder ---")
    await seed_basins()

    print("\n--- 6/9: Running dataset_seeder ---")
    await seed_datasets()

    print("\n--- 7/9: Running dataset_timeseries_seeder ---")
    await seed_dataset_timeseries()

    print("\n--- 8/9: Running project_seeder ---")
    await seed_projects()

    # print("\n--- 8/9: Running project_simulation_seeder ---")
    # await seed_project_simulations()

    print("\nAll specified seeders executed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
