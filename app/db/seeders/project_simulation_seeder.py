import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import uuid

from sqlalchemy import select, func, or_

from app.db.database import async_session
from app.models.basin_parameter import BasinParameters
from app.models.calibrations import Calibration
from app.models.dataset import Dataset
from app.models.dataset_project_relation import DatasetProjectRelation
from app.models.project import Project
from app.models.project_basin_parameter import ProjectBasinParameter
from app.models.project_method_parameter import ProjectMethodParameter
from app.models.simulation import Simulation
from app.models.simulation_metric import SimulationMetric
from app.models.user import User
from app.modules.projects.schemas.project_data import ProjectStatus, OutputResolution


class ProjectSimulationSeeder:
    """Seeder class for dummy simulations, calibrations, and child projects."""

    def __init__(self) -> None:
        pass

    async def seed(self, force: bool = False) -> None:
        async with async_session() as session:
            simulation_count = await session.scalar(select(func.count()).select_from(Simulation))
            if simulation_count > 0 and not force:
                print("Project simulations already exist. Skipping seeding.")
                return

            # 1. Retrieve the target project: DAS Plumbon Flood Mitigation Study
            project = await session.scalar(
                select(Project).where(Project.name == "DAS Plumbon Flood Mitigation Study")
            )
            if not project:
                project = await session.scalar(
                    select(Project).where(Project.parent_project_uid.is_(None)).limit(1)
                )

            if not project:
                print("Error: Target project 'DAS Plumbon Flood Mitigation Study' not found. Please run project_seeder first.")
                return

            # Check if simulation history has already been seeded for this project
            existing_sims = (
                await session.scalars(
                    select(Simulation).where(Simulation.project_uid == project.uid)
                )
            ).all()

            if existing_sims and force:
                # Delete existing child projects, simulations, calibrations for clean state
                child_projects = (
                    await session.scalars(
                        select(Project).where(Project.parent_project_uid == project.uid)
                    )
                ).all()
                for cp in child_projects:
                    await session.delete(cp)

                calibrations = (
                    await session.scalars(
                        select(Calibration).where(Calibration.project_uid == project.uid)
                    )
                ).all()
                for cal in calibrations:
                    await session.delete(cal)

                for sim in existing_sims:
                    await session.delete(sim)

                await session.flush()

            # Retrieve default user
            db_user = await session.scalar(select(User).limit(1))
            user_uid = db_user.uid if db_user else project.created_by

            # Retrieve basin parameters for copying to child projects
            basin_param = await session.scalar(
                select(BasinParameters).where(BasinParameters.basin_uid == project.basin_uid)
            )

            # 2. Ensure datasets exist: Ciliwung_Daily-2026 and Ciliwung_Projection-2027
            dataset_daily = await session.scalar(
                select(Dataset).where(Dataset.name == "Ciliwung_Daily-2026")
            )
            if not dataset_daily:
                dataset_daily = Dataset(
                    uid = uuid.uuid7(),
                    basin_uid = project.basin_uid,
                    name = "Ciliwung_Daily-2026",
                    et_source_type = "manual",
                    input_resolution = "daily",
                    normalization_mode = "automatic",
                    start_date = datetime(2026, 1, 1, tzinfo = timezone.utc),
                    end_date = datetime(2026, 12, 31, tzinfo = timezone.utc),
                    status = "valid",
                    created_by = user_uid
                )
                session.add(dataset_daily)
                await session.flush()

            dataset_proj = await session.scalar(
                select(Dataset).where(Dataset.name == "Ciliwung_Projection-2027")
            )
            if not dataset_proj:
                dataset_proj = Dataset(
                    uid = uuid.uuid7(),
                    basin_uid = project.basin_uid,
                    name = "Ciliwung_Projection-2027",
                    et_source_type = "manual",
                    input_resolution = "daily",
                    normalization_mode = "automatic",
                    start_date = datetime(2027, 1, 1, tzinfo = timezone.utc),
                    end_date = datetime(2027, 12, 31, tzinfo = timezone.utc),
                    status = "valid",
                    created_by = user_uid
                )
                session.add(dataset_proj)
                await session.flush()

            # Link datasets to parent project if relation does not exist
            rel_daily = await session.scalar(
                select(DatasetProjectRelation).where(
                    DatasetProjectRelation.dataset_uid == dataset_daily.uid,
                    DatasetProjectRelation.project_uid == project.uid
                )
            )
            if not rel_daily:
                session.add(
                    DatasetProjectRelation(
                        uid = uuid.uuid7(),
                        dataset_uid = dataset_daily.uid,
                        project_uid = project.uid,
                        created_by = user_uid
                    )
                )
                await session.flush()

            # 3. Create Child Scenario Project (Climate Change 2050)
            child_1_uid = uuid.uuid7()
            child_project_1 = Project(
                uid = child_1_uid,
                parent_project_uid = project.uid,
                basin_uid = project.basin_uid,
                name = "Climate Change 2050",
                description = "Climate change projection scenario simulation",
                simulation_resolution = project.simulation_resolution,
                methods = list(project.methods) if project.methods else ["fj-mock", "nreca"],
                is_scenario = True,
                status = ProjectStatus.RUNNING.value,
                created_by = user_uid,
                created_at = datetime(2026, 6, 11, 22, 56, 12, tzinfo = timezone.utc)
            )
            session.add(child_project_1)
            await session.flush()

            # Basin & method parameters and dataset relations for child project
            if basin_param:
                session.add(
                    ProjectBasinParameter(
                        uid = uuid.uuid7(),
                        project_uid = child_1_uid,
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

            session.add_all([
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = child_1_uid,
                    method_name = "fj-mock",
                    parameter_key = "initial_soil_moisture",
                    parameter_value = 150.0,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = child_1_uid,
                    method_name = "fj-mock",
                    parameter_key = "groundwater_recession_coeff",
                    parameter_value = 0.85,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = child_1_uid,
                    method_name = "nreca",
                    parameter_key = "nominal_capacity",
                    parameter_value = 200.0,
                    created_by = user_uid
                ),
                ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = child_1_uid,
                    method_name = "nreca",
                    parameter_key = "psub",
                    parameter_value = 0.5,
                    created_by = user_uid
                )
            ])

            session.add(
                DatasetProjectRelation(
                    uid = uuid.uuid7(),
                    dataset_uid = dataset_proj.uid,
                    project_uid = child_1_uid,
                    created_by = user_uid
                )
            )
            await session.flush()

            # 4. Item 1: Baseline Simulation on parent project
            # createdAt: '10-06-2026 09:12:12', methods: project.methods, status: 'completed', nse: 0.876, rmse: 12.4
            sim_baseline_uid = uuid.uuid7()
            sim_baseline = Simulation(
                uid = sim_baseline_uid,
                project_uid = project.uid,
                calibration_uid = None,
                dataset_uid = dataset_daily.uid,
                name = "Baseline Simulation",
                methods = list(project.methods) if project.methods else ["fj-mock", "nreca"],
                status = "completed",
                scheduled_at = datetime(2026, 6, 10, 9, 12, 12, tzinfo = timezone.utc),
                started_at = datetime(2026, 6, 10, 9, 12, 15, tzinfo = timezone.utc),
                completed_at = datetime(2026, 6, 10, 9, 16, 45, tzinfo = timezone.utc),
                created_at = datetime(2026, 6, 10, 9, 12, 12, tzinfo = timezone.utc)
            )
            session.add(sim_baseline)
            
            for method in sim_baseline.methods:
                is_fj = method == "fj-mock"
                sim_baseline_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = sim_baseline_uid,
                    method = method,
                    nse = Decimal("0.876") if is_fj else Decimal("0.842"),
                    rmse = Decimal("12.4") if is_fj else Decimal("14.1"),
                    pbias = Decimal("8.3") if is_fj else Decimal("9.7"),
                    coefficient_of_determination = Decimal("0.890") if is_fj else Decimal("0.865")
                )
                session.add(sim_baseline_metric)

            # 5. Item 2: Cal-A Simulation (Calibration)
            # name: 'Cal-A Simulation', calibration: 'Run A', methods: project.methods, status: 'completed',
            # nse: 0.912, rmse: 9.8, createdAt: '12-06-2026 14:05:23'
            cal_a_uid = uuid.uuid7()
            cal_a = Calibration(
                uid = cal_a_uid,
                project_uid = project.uid,
                name = "Calibration Run A",
                description = "Run A",
                parameter_change = [
                    {"key": "initial_soil_moisture", "value": 160.0},
                    {"key": "groundwater_recession_coeff", "value": 0.88}
                ],
                created_by = user_uid,
                created_at = datetime(2026, 6, 12, 14, 5, 23, tzinfo = timezone.utc)
            )
            session.add(cal_a)
            await session.flush()

            sim_cal_a_uid = uuid.uuid7()
            sim_cal_a = Simulation(
                uid = sim_cal_a_uid,
                project_uid = project.uid,
                calibration_uid = cal_a_uid,
                dataset_uid = dataset_daily.uid,
                name = "Cal-A Simulation",
                methods = list(project.methods) if project.methods else ["fj-mock", "nreca"],
                status = "completed",
                scheduled_at = datetime(2026, 6, 12, 14, 5, 23, tzinfo = timezone.utc),
                started_at = datetime(2026, 6, 12, 14, 5, 25, tzinfo = timezone.utc),
                completed_at = datetime(2026, 6, 12, 14, 9, 10, tzinfo = timezone.utc),
                created_at = datetime(2026, 6, 12, 14, 5, 23, tzinfo = timezone.utc)
            )
            session.add(sim_cal_a)
            
            for method in sim_cal_a.methods:
                is_fj = method == "fj-mock"
                sim_cal_a_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = sim_cal_a_uid,
                    method = method,
                    nse = Decimal("0.912") if is_fj else Decimal("0.885"),
                    rmse = Decimal("9.8") if is_fj else Decimal("11.2"),
                    pbias = Decimal("6.5") if is_fj else Decimal("7.8"),
                    coefficient_of_determination = Decimal("0.925") if is_fj else Decimal("0.898")
                )
                session.add(sim_cal_a_metric)

            # 6. Item 3: Cal-B Simulation (Calibration)
            # name: 'Cal-B Simulation', calibration: 'Run B', methods: project.methods, status: 'completed',
            # nse: 0.924, rmse: 8.2, createdAt: '15-06-2026 10:44:23'
            cal_b_uid = uuid.uuid7()
            cal_b = Calibration(
                uid = cal_b_uid,
                project_uid = project.uid,
                name = "Calibration Run B",
                description = "Run B",
                parameter_change = [
                    {"key": "nominal_capacity", "value": 210.0},
                    {"key": "psub", "value": 0.55}
                ],
                created_by = user_uid,
                created_at = datetime(2026, 6, 15, 10, 44, 23, tzinfo = timezone.utc)
            )
            session.add(cal_b)
            await session.flush()

            sim_cal_b_uid = uuid.uuid7()
            sim_cal_b = Simulation(
                uid = sim_cal_b_uid,
                project_uid = project.uid,
                calibration_uid = cal_b_uid,
                dataset_uid = dataset_daily.uid,
                name = "Cal-B Simulation",
                methods = list(project.methods) if project.methods else ["fj-mock", "nreca"],
                status = "completed",
                scheduled_at = datetime(2026, 6, 15, 10, 44, 23, tzinfo = timezone.utc),
                started_at = datetime(2026, 6, 15, 10, 44, 26, tzinfo = timezone.utc),
                completed_at = datetime(2026, 6, 15, 10, 48, 55, tzinfo = timezone.utc),
                created_at = datetime(2026, 6, 15, 10, 44, 23, tzinfo = timezone.utc)
            )
            session.add(sim_cal_b)
            
            for method in sim_cal_b.methods:
                is_fj = method == "fj-mock"
                sim_cal_b_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = sim_cal_b_uid,
                    method = method,
                    nse = Decimal("0.924") if is_fj else Decimal("0.905"),
                    rmse = Decimal("8.2") if is_fj else Decimal("9.6"),
                    pbias = Decimal("5.4") if is_fj else Decimal("6.7"),
                    coefficient_of_determination = Decimal("0.938") if is_fj else Decimal("0.918")
                )
                session.add(sim_cal_b_metric)

            # 7. Simulations for Child Scenario Project (Item 4: CC Simulation running, Item 5: CC Simulation pending)
            sim_child_1_uid = uuid.uuid7()
            sim_child_1 = Simulation(
                uid = sim_child_1_uid,
                project_uid = child_1_uid,
                calibration_uid = None,
                dataset_uid = dataset_proj.uid,
                name = "CC Simulation",
                methods = list(child_project_1.methods),
                status = "running",
                scheduled_at = datetime(2026, 6, 11, 22, 56, 12, tzinfo = timezone.utc),
                started_at = datetime(2026, 6, 11, 22, 56, 15, tzinfo = timezone.utc),
                completed_at = None,
                created_at = datetime(2026, 6, 11, 22, 56, 12, tzinfo = timezone.utc)
            )
            session.add(sim_child_1)
            
            for method in sim_child_1.methods:
                sim_child_1_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = sim_child_1_uid,
                    method = method,
                    nse = None,
                    rmse = None,
                    pbias = None,
                    coefficient_of_determination = None
                )
                session.add(sim_child_1_metric)

            sim_child_2_uid = uuid.uuid7()
            sim_child_2 = Simulation(
                uid = sim_child_2_uid,
                project_uid = child_1_uid,
                calibration_uid = None,
                dataset_uid = dataset_proj.uid,
                name = "CC Simulation",
                methods = list(child_project_1.methods),
                status = "pending",
                scheduled_at = datetime(2026, 6, 11, 22, 56, 12, tzinfo = timezone.utc),
                started_at = None,
                completed_at = None,
                created_at = datetime(2026, 6, 11, 22, 56, 12, tzinfo = timezone.utc)
            )
            session.add(sim_child_2)
            
            for method in sim_child_2.methods:
                sim_child_2_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = sim_child_2_uid,
                    method = method,
                    nse = None,
                    rmse = None,
                    pbias = None,
                    coefficient_of_determination = None
                )
                session.add(sim_child_2_metric)

            await session.commit()
            print("Project simulations, calibrations, and child projects seeded successfully.")


async def seed_project_simulations(force: bool = False) -> None:
    seeder = ProjectSimulationSeeder()
    await seeder.seed(force = force)


if __name__ == "__main__":
    asyncio.run(seed_project_simulations())
