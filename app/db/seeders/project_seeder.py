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


async def seed_projects() -> None:
    """Insert sample projects, basin parameters, and method parameters if empty."""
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
                    uid=project_1_uid,
                    basin_uid=basins[0].uid,
                    name="Citarum Flood Mitigation Study",
                    description="A comprehensive simulation to study flood mitigation strategies in the Upper Citarum Basin.",
                    simulation_resolution="biweekly",
                    method=["fj-mock", "nreca"],
                    start_date=now - timedelta(days=365),
                    end_date=now,
                    is_scenario=False,
                    status="active",
                    created_by=user_uid
                ),
                Project(
                    uid=project_2_uid,
                    basin_uid=basins[1 % len(basins)].uid,
                    name="Brantas Highland Water Quality",
                    description="Scenario analysis for water quality improvement in agricultural areas.",
                    simulation_resolution="monthly",
                    method=["nreca"],
                    start_date=now - timedelta(days=180),
                    end_date=now + timedelta(days=180),
                    is_scenario=True,
                    status="draft",
                    created_by=user_uid
                )
            ]
            
            project_basin_parameters = []
            for project in projects:
                basin_param = basin_params_map.get(project.basin_uid)
                if basin_param:
                    project_basin_parameters.append(
                        ProjectBasinParameter(
                            uid=uuid.uuid7(),
                            project_uid=project.uid,
                            infiltration_coefficient=basin_param.infiltration_coefficient,
                            runoff_coefficient=basin_param.runoff_coefficient,
                            soil_moisture_capacity_mm=basin_param.soil_moisture_capacity_in_mm,
                            baseflow_factor=basin_param.baseflow_factor,
                            exposed_surface_factor=basin_param.exposed_surface_factor,
                            basin_default_parameters=["infiltration_coefficient", "runoff_coefficient"],
                            created_by=user_uid
                        )
                    )
            
            project_method_parameters = []
            # For Citarum (project_1), methods: fj-mock, nreca
            project_method_parameters.extend([
                ProjectMethodParameter(
                    uid=uuid.uuid7(),
                    project_uid=project_1_uid,
                    method_name="fj-mock",
                    parameter_key="initial_soil_moisture",
                    parameter_value=150.0,
                    created_by=user_uid
                ),
                ProjectMethodParameter(
                    uid=uuid.uuid7(),
                    project_uid=project_1_uid,
                    method_name="fj-mock",
                    parameter_key="groundwater_recession_coeff",
                    parameter_value=0.85,
                    created_by=user_uid
                ),
                ProjectMethodParameter(
                    uid=uuid.uuid7(),
                    project_uid=project_1_uid,
                    method_name="nreca",
                    parameter_key="nominal_capacity",
                    parameter_value=200.0,
                    created_by=user_uid
                )
            ])
            # For Brantas (project_2), methods: nreca
            project_method_parameters.extend([
                ProjectMethodParameter(
                    uid=uuid.uuid7(),
                    project_uid=project_2_uid,
                    method_name="nreca",
                    parameter_key="nominal_capacity",
                    parameter_value=250.0,
                    created_by=user_uid
                ),
                ProjectMethodParameter(
                    uid=uuid.uuid7(),
                    project_uid=project_2_uid,
                    method_name="nreca",
                    parameter_key="psub",
                    parameter_value=0.5,
                    created_by=user_uid
                )
            ])

            session.add_all(projects)
            session.add_all(project_basin_parameters)
            session.add_all(project_method_parameters)
            
            await session.commit()
            print("Projects, Basin Parameters, and Method Parameters seeded successfully.")
        else:
            print("Projects already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_projects())
