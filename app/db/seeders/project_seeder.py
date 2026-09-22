import uuid
import asyncio
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.project import Project
from app.models.basin import Basin
from app.models.user import User
from app.models.project_basin_parameter import ProjectBasinParameter
from app.models.project_method_parameter import ProjectMethodParameter
from app.models.basin_parameter import BasinParameters
from app.models.dataset import Dataset
from app.models.dataset_project_relation import DatasetProjectRelation
from app.modules.projects.schemas.project_data import ProjectStatus, OutputResolution


async def seed_projects() -> None:
    # Insert sample projects, basin parameters, and method parameters if empty.
    async with async_session() as session:
        project_count = await session.scalar(select(func.count()).select_from(Project))
        if project_count == 0:
            basins = (await session.scalars(select(Basin))).all()
            if len(basins) < 1:
                print("Error: Not enough basins found. Please run basin_seeder first.")
                return
            
            basin_params = (await session.scalars(select(BasinParameters))).all()
            basin_params_map = {basin_param.basin_uid: basin_param for basin_param in basin_params}

            db_user = await session.scalar(select(User).limit(1))
            user_uid = db_user.uid if db_user else None
            
            now = datetime.now(timezone.utc)

            project_1_uid = uuid.uuid7()
            project_2_uid = uuid.uuid7()

            projects = [
                Project(
                    uid = project_1_uid,
                    basin_uid = basins[0].uid,
                    name = "DAS Plumbon Flood Mitigation Study",
                    description = "A comprehensive simulation to study flood mitigation strategies in the DAS Plumbon Basin.",
                    simulation_resolution = OutputResolution.BIWEEKLY.value,
                    methods = ["fj-mock", "nreca"],
                    is_scenario = False,
                    status = ProjectStatus.READY.value,
                    created_by = user_uid
                ),
                Project(
                    uid = project_2_uid,
                    basin_uid = basins[1 % len(basins)].uid,
                    name = "DAS Bringin Highland Water Quality",
                    description = "Scenario analysis for water quality improvement in agricultural areas within the DAS Bringin Basin.",
                    simulation_resolution = OutputResolution.MONTHLY.value,
                    methods = ["nreca"],
                    is_scenario = True,
                    status = ProjectStatus.DRAFT.value,
                    created_by = user_uid
                )
            ]
            
            project_basin_parameters = []
            for project in projects:
                basin_param = basin_params_map.get(project.basin_uid)
                if basin_param:
                    project_basin_parameters.append(
                        ProjectBasinParameter(
                            uid = uuid.uuid7(),
                            project_uid = project.uid,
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
                    )
            
            project_method_parameters = []
            # For project_1, methods: fj-mock, nreca
            project_method_parameters.extend([
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_1_uid,
                    method_name = "fj-mock",
                    parameter_key = "initial_soil_moisture",
                    parameter_value = 150.0,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_1_uid,
                    method_name = "fj-mock",
                    parameter_key = "groundwater_recession_coeff",
                    parameter_value = 0.85,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_1_uid,
                    method_name = "nreca",
                    parameter_key = "nominal_capacity",
                    parameter_value = 200.0,
                    created_by = user_uid
                )
            ])
            # For project_2, methods: nreca
            project_method_parameters.extend([
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_2_uid,
                    method_name = "nreca",
                    parameter_key = "nominal_capacity",
                    parameter_value = 250.0,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_2_uid,
                    method_name = "nreca",
                    parameter_key = "psub",
                    parameter_value = 0.5,
                    created_by = user_uid
                )
            ])

            session.add_all(projects)
            session.add_all(project_basin_parameters)
            session.add_all(project_method_parameters)

            dataset = await session.scalar(select(Dataset).limit(1))
            if dataset:
                dataset_project_relations = [
                    DatasetProjectRelation(
                        uid = uuid.uuid7(),
                        dataset_uid = dataset.uid,
                        project_uid = project_1_uid,
                        created_by = user_uid
                    )
                ]
                session.add_all(dataset_project_relations)
            
            await session.commit()
            print("Projects, Basin Parameters, and Method Parameters seeded successfully.")
        else:
            print("Projects already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_projects())
