import asyncio
import sys
import uuid
from sqlalchemy import select, func, delete

from app.db.seeders.access_seeder import default_organization_session
from app.models.project import Project
from app.models.basin import Basin
from app.models.user import User
from app.models.project_basin_parameter import ProjectBasinParameter
from app.models.project_method_parameter import ProjectMethodParameter
from app.models.basin_parameter import BasinParameters
from app.models.dataset import Dataset
from app.models.dataset_project_relation import DatasetProjectRelation
from app.models.calibration import Calibration
from app.db.seeders.dataset_seeder import COMBINED_DATASETS
from app.modules.projects.schemas.project_data import ProjectStatus, OutputResolution


def _get_project_definitions() -> list[dict]:
    return [
        # Basin 1: DAS Plumbon
        {
            "basin_index": 0,
            "name": "DAS Plumbon Flood Mitigation Study",
            "description": "A comprehensive simulation to study flood mitigation strategies in the DAS Plumbon Basin.",
            "simulation_resolution": OutputResolution.BIWEEKLY.value,
            "methods": ["fj-mock", "nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 0,
            "calibration": {
                "name": "Calibration Run 1",
                "description": "Calibrated soil moisture and recession coefficient for DAS Plumbon",
                "parameter_change": [
                    {"key": "initial_soil_moisture", "value": 160.0},
                    {"key": "groundwater_recession_coeff", "value": 0.88}
                ]
            }
        },
        {
            "basin_index": 0,
            "name": "DAS Plumbon Monsoonal Runoff Assessment",
            "description": "FJ-Mock hydrological analysis of monsoon precipitation runoff in DAS Plumbon.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["fj-mock"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 1,
            "calibration": None
        },
        {
            "basin_index": 0,
            "name": "DAS Plumbon Water Balance Analysis",
            "description": "NRECA water balance and recharge modeling for DAS Plumbon.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 2,
            "calibration": None
        },
        # Basin 2: DAS Bringin
        {
            "basin_index": 1,
            "name": "DAS Bringin Integrated Hydrology Study",
            "description": "Comparative assessment of FJ-Mock and NRECA models for DAS Bringin catchment area.",
            "simulation_resolution": OutputResolution.BIWEEKLY.value,
            "methods": ["fj-mock", "nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 0,
            "calibration": {
                "name": "Calibration Run 1",
                "description": "Calibrated nominal capacity and psub for DAS Bringin",
                "parameter_change": [
                    {"key": "nominal_capacity", "value": 220.0},
                    {"key": "psub", "value": 0.52}
                ]
            }
        },
        {
            "basin_index": 1,
            "name": "DAS Bringin Surface Discharge Model",
            "description": "FJ-Mock surface discharge simulation for DAS Bringin upper river reach.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["fj-mock"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 1,
            "calibration": None
        },
        {
            "basin_index": 1,
            "name": "DAS Bringin Highland Water Quality",
            "description": "Scenario analysis for water quality and agricultural watershed management in DAS Bringin Basin.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": True,
            "dataset_index": 2,
            "calibration": None
        },
        # Basin 3: Embung Ngadirgo
        {
            "basin_index": 2,
            "name": "Embung Ngadirgo Retention Capacity Study",
            "description": "Hydrological evaluation of storage retention and dependable flow using FJ-Mock and NRECA.",
            "simulation_resolution": OutputResolution.BIWEEKLY.value,
            "methods": ["fj-mock", "nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 0,
            "calibration": None
        },
        {
            "basin_index": 2,
            "name": "Embung Ngadirgo Peak Flow Simulation",
            "description": "FJ-Mock streamflow routing and peak runoff calculation for Embung Ngadirgo reservoir.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["fj-mock"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 1,
            "calibration": None
        },
        {
            "basin_index": 2,
            "name": "Embung Ngadirgo Baseflow Evaluation",
            "description": "NRECA low-flow and groundwater replenishment analysis under drought scenarios.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["nreca"],
            "status": ProjectStatus.DRAFT.value,
            "is_scenario": False,
            "dataset_index": 2,
            "calibration": None
        },
        # Multi-year projects on the combined datasets (dataset_seeder.COMBINED_DATASETS), linked by dataset_name
        # instead of dataset_index, ready so the scheduler simulates them once the dataset is normalized
        {
            "basin_index": 0,
            "name": "DAS Plumbon 2002-2004 Monthly Simulation",
            "description": "FJ-Mock and NRECA over three years (2002-2004) of DAS Plumbon data.",
            "simulation_resolution": OutputResolution.MONTHLY.value,
            "methods": ["fj-mock", "nreca"],
            "status": ProjectStatus.READY.value,
            "is_scenario": False,
            "dataset_name": "Sample Dataset 2002-2004",
            "calibration": None
        },
        {
            "basin_index": 0,
            "name": "DAS Plumbon 2001-2010 Biweekly Simulation",
            "description": "FJ-Mock and NRECA over ten years (2001-2010) of DAS Plumbon data.",
            "simulation_resolution": OutputResolution.BIWEEKLY.value,
            "methods": ["fj-mock", "nreca"],
            "status": ProjectStatus.READY.value,
            "is_scenario": False,
            "dataset_name": "Sample Dataset 2001-2010",
            "calibration": None
        }
    ]


def _create_method_parameters(
    project_uid: uuid.UUID,
    methods: list[str],
    user_uid: uuid.UUID | None
) -> list[ProjectMethodParameter]:
    params = []
    if "fj-mock" in methods:
        params.extend([
            ProjectMethodParameter(
                uid = uuid.uuid7(),
                project_uid = project_uid,
                method_name = "fj-mock",
                parameter_key = "initial_soil_moisture",
                parameter_value = 150.0,
                created_by = user_uid
            ),
            ProjectMethodParameter(
                uid = uuid.uuid7(),
                project_uid = project_uid,
                method_name = "fj-mock",
                parameter_key = "groundwater_recession_coeff",
                parameter_value = 0.85,
                created_by = user_uid
            )
        ])
    if "nreca" in methods:
        params.extend([
            ProjectMethodParameter(
                uid = uuid.uuid7(),
                project_uid = project_uid,
                method_name = "nreca",
                parameter_key = "nominal_capacity",
                parameter_value = 200.0,
                created_by = user_uid
            ),
            ProjectMethodParameter(
                uid = uuid.uuid7(),
                project_uid = project_uid,
                method_name = "nreca",
                parameter_key = "psub",
                parameter_value = 0.5,
                created_by = user_uid
            )
        ])
    return params


def _create_basin_parameter(
    project_uid: uuid.UUID,
    basin_param: BasinParameters,
    user_uid: uuid.UUID | None
) -> ProjectBasinParameter:
    return ProjectBasinParameter(
        uid = uuid.uuid7(),
        project_uid = project_uid,
        infiltration_coefficient = basin_param.infiltration_coefficient,
        runoff_coefficient = basin_param.runoff_coefficient,
        soil_moisture_capacity_mm = basin_param.soil_moisture_capacity_in_mm,
        baseflow_factor = basin_param.baseflow_factor,
        exposed_surface_factor = basin_param.exposed_surface_factor,
        soil_heat_flux_density = basin_param.soil_heat_flux_density,
        shortcut_constant = basin_param.shortcut_constant,
        correction_factor = basin_param.correction_factor,
        aerodynamic_roughness_multiplier = basin_param.aerodynamic_roughness_multiplier,
        static_buoyancy_constant = basin_param.static_buoyancy_constant,
        wind_sensitivity_scaling_factor = basin_param.wind_sensitivity_scaling_factor,
        angstrom_regression_constant = basin_param.angstrom_regression_constant,
        albedo = basin_param.albedo,
        basin_default_parameters = ["infiltration_coefficient", "runoff_coefficient"],
        created_by = user_uid
    )


async def seed_projects(force: bool = False) -> None:
    # Insert sample projects across basins with method and basin parameters
    async with default_organization_session() as session:
        project_count = await session.scalar(select(func.count()).select_from(Project))
        if project_count > 0 and not force:
            print("Projects already exist. Use force=True to re-seed. Skipping seeding.")
            return

        if force and project_count > 0:
            print("Force flag detected. Deleting existing projects...")
            await session.execute(delete(Project))
            await session.commit()

        # Retrieve basins that have datasets
        basin_uids_with_datasets = (await session.scalars(select(Dataset.basin_uid).distinct())).all()
        basins = (await session.scalars(
            select(Basin).where(Basin.uid.in_(basin_uids_with_datasets)).order_by(Basin.id)
        )).all()

        if len(basins) < 1:
            print("Error: No basins with datasets found. Please run basin_seeder and dataset_seeder first.")
            return

        basin_params = (await session.scalars(select(BasinParameters))).all()
        basin_params_map = {bp.basin_uid: bp for bp in basin_params}

        db_user = await session.scalar(select(User).limit(1))
        user_uid = db_user.uid if db_user else None

        datasets = (await session.scalars(select(Dataset).order_by(Dataset.id))).all()
        datasets_by_name = {dataset.name: dataset for dataset in datasets}
        datasets_by_basin: dict[uuid.UUID, list[Dataset]] = {}
        for dataset in datasets:
            # Combined datasets are only linked by dataset_name, so dataset_index picks stay the same
            if dataset.name in COMBINED_DATASETS:
                continue
            datasets_by_basin.setdefault(dataset.basin_uid, []).append(dataset)

        project_defs = _get_project_definitions()
        projects_to_insert = []
        basin_parameters_to_insert = []
        method_parameters_to_insert = []
        relations_to_insert = []
        calibrations_to_insert = []

        for pdef in project_defs:
            # A definition with dataset_name is linked to that dataset and its basin
            named_dataset = datasets_by_name.get(pdef["dataset_name"]) if "dataset_name" in pdef else None
            if "dataset_name" in pdef and not named_dataset:
                print(f"Skipping {pdef['name']}: dataset {pdef['dataset_name']} not found. Please run dataset_seeder first.")
                continue
            basin_idx = pdef["basin_index"] % len(basins)
            basin = next((b for b in basins if b.uid == named_dataset.basin_uid), None) if named_dataset else basins[basin_idx]
            if basin is None:
                continue
            project_uid = uuid.uuid7()

            project = Project(
                uid = project_uid,
                basin_uid = basin.uid,
                name = pdef["name"],
                description = pdef["description"],
                simulation_resolution = pdef["simulation_resolution"],
                methods = pdef["methods"],
                is_scenario = pdef["is_scenario"],
                status = pdef["status"],
                created_by = user_uid
            )
            projects_to_insert.append(project)

            # Link basin parameter
            basin_param = basin_params_map.get(basin.uid)
            if basin_param:
                basin_parameters_to_insert.append(
                    _create_basin_parameter(project_uid, basin_param, user_uid)
                )

            # Link method parameters
            method_parameters_to_insert.extend(
                _create_method_parameters(project_uid, pdef["methods"], user_uid)
            )

            # Link dataset
            basin_datasets = datasets_by_basin.get(basin.uid, [])
            if named_dataset:
                relations_to_insert.append(
                    DatasetProjectRelation(
                        uid = uuid.uuid7(),
                        dataset_uid = named_dataset.uid,
                        project_uid = project_uid,
                        created_by = user_uid
                    )
                )
            elif basin_datasets:
                dataset_idx = pdef["dataset_index"] % len(basin_datasets)
                chosen_dataset = basin_datasets[dataset_idx]
                relations_to_insert.append(
                    DatasetProjectRelation(
                        uid = uuid.uuid7(),
                        dataset_uid = chosen_dataset.uid,
                        project_uid = project_uid,
                        created_by = user_uid
                    )
                )

            # Optional calibration without simulation
            calib_def = pdef.get("calibration")
            if calib_def:
                calibrations_to_insert.append(
                    Calibration(
                        uid = uuid.uuid7(),
                        project_uid = project_uid,
                        name = calib_def["name"],
                        description = calib_def["description"],
                        parameter_change = calib_def["parameter_change"],
                        status = ProjectStatus.DRAFT.value,
                        created_by = user_uid
                    )
                )

        session.add_all(projects_to_insert)
        await session.flush()

        session.add_all(basin_parameters_to_insert)
        session.add_all(method_parameters_to_insert)
        session.add_all(relations_to_insert)
        session.add_all(calibrations_to_insert)

        await session.commit()
        print(f"Successfully seeded {len(projects_to_insert)} projects across {len(basins)} basins.")
        print(f"Added {len(calibrations_to_insert)} calibration records (without simulations).")


if __name__ == "__main__":
    force_flag = "--no-force" not in sys.argv
    asyncio.run(seed_projects(force = force_flag))
