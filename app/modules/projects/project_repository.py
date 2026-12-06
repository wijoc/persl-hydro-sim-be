import uuid
from collections import defaultdict
from decimal import Decimal
from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete, true, union_all, literal
from sqlalchemy.orm import aliased

from app.models.project import Project
from app.models.basin import Basin
from app.models.basin_parameter import BasinParameters
from app.models.simulation import Simulation
from app.models.project_basin_parameter import ProjectBasinParameter
from app.models.project_method_parameter import ProjectMethodParameter
from app.models.dataset_project_relation import DatasetProjectRelation
from app.models.dataset import Dataset
from app.models.simulation_metric import SimulationMetric
from app.models.calibration import Calibration

from app.modules.basins.basin_repository import logger
from app.modules.basins.schemas import BasinUpdateRequest
from app.modules.projects.schemas.project_create import ProjectCreateRequest
from app.modules.projects.schemas.project_data import ET_PARAMETER_KEYS, ProjectStatus

import uuid

import logging


logger = logging.getLogger(__name__)

# Personal Notes :
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class ProjectRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def select_all(self) -> list[Project]:
        results = await self.db.executed(select(Project).where(Project.deleted_at.is_(None)).order_by(Project.created_at.desc()))
        return results.scalars().all()

    async def select_projects_by_status(self, status: str) -> list[Project]:
        stmt = (
            select(Project)
            .where(Project.status == status, Project.deleted_at.is_(None))
            .order_by(Project.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def select_projects_with_last_run_by_filter(self, filters: dict) -> list[dict]:
        last_simulation_subq = (
            select(Simulation.started_at)
            .where(Simulation.project_uid == Project.uid)
            .order_by(desc(Simulation.created_at))
            .limit(1)
            .correlate(Project)
            .lateral("last_simulation")
        )

        next_simulation_subq = (
            select(Simulation.scheduled_at)
            .where(Simulation.project_uid == Project.uid)
            .where(Simulation.scheduled_at > func.now())
            .order_by(asc(Simulation.scheduled_at))
            .limit(1)
            .correlate(Project)
            .lateral("next_simulation")
        )

        # Main query and append 2 sub-queries
        ParentProject = aliased(Project)

        stmt = (
            select(
                Project.id,
                Project.uid,
                Project.name,
                Project.simulation_resolution.label("resolution"),
                Project.methods.label("methods"),
                Project.is_scenario,
                Project.status,
                Project.created_at,
                Basin.uid.label("basin_uid"),
                Basin.name.label("basin_name"),
                ParentProject.uid.label("parent_uid"),
                ParentProject.name.label("parent_name"),
                Dataset.uid.label("dataset_uid"),
                Dataset.name.label("dataset_name"),
                Dataset.input_resolution.label("dataset_input_resolution"),
                Dataset.start_date.label("dataset_start_date"),
                Dataset.end_date.label("dataset_end_date"),
                last_simulation_subq.c.started_at.label("last_simulation_run"),
                next_simulation_subq.c.scheduled_at.label("next_simulation_schedule"),
            )
            .outerjoin(ParentProject, ParentProject.uid == Project.parent_project_uid)
            .outerjoin(Basin, Basin.uid == Project.basin_uid)
            .outerjoin(DatasetProjectRelation, (DatasetProjectRelation.project_uid == Project.uid) & (DatasetProjectRelation.deleted_at.is_(None)))
            .outerjoin(Dataset, (Dataset.uid == DatasetProjectRelation.dataset_uid) & (Dataset.deleted_at.is_(None)))
            .outerjoin(last_simulation_subq, true())
            .outerjoin(next_simulation_subq, true())
            .where(Project.deleted_at.is_(None))
        )

        # Apply filters
        status = filters.get("status")
        if status:
            stmt = stmt.where(Project.status.in_(status))

        basin_uid = filters.get("basin_uid")
        if basin_uid:
            stmt = stmt.where(Project.basin_uid.in_(basin_uid))

        search = filters.get("search")
        if search:
            stmt = stmt.where(Project.name.ilike(f"%{search}%"))

        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")

        order_column = getattr(Project, order_by, Project.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Project.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Project.uid))

        offset = filters.get("offset")
        limit = filters.get("limit")

        stmt = stmt.offset(offset).limit(limit)


        result = await self.db.execute(stmt)

        projects = []
        for row in result.all():
            row_dict = dict(row._mapping)
            # Map basin to a nested dictionary
            row_dict["basin"] = {
                "uid": row_dict.pop("basin_uid", None),
                "name": row_dict.pop("basin_name", None),
            }
            if row_dict.get("parent_uid"):
                row_dict["parent"] = {
                    "uid": row_dict.pop("parent_uid"),
                    "name": row_dict.pop("parent_name"),
                }
            else:
                row_dict.pop("parent_uid", None)
                row_dict.pop("parent_name", None)
                row_dict["parent"] = None

            if row_dict.get("dataset_uid"):
                row_dict["dataset"] = {
                    "uid": row_dict.pop("dataset_uid"),
                    "name": row_dict.pop("dataset_name"),
                    "input_resolution": row_dict.pop("dataset_input_resolution"),
                    "start_date": row_dict.pop("dataset_start_date"),
                    "end_date": row_dict.pop("dataset_end_date"),
                }
            else:
                row_dict.pop("dataset_uid", None)
                row_dict.pop("dataset_name", None)
                row_dict.pop("dataset_input_resolution", None)
                row_dict.pop("dataset_start_date", None)
                row_dict.pop("dataset_end_date", None)
                row_dict["dataset"] = None
            projects.append(row_dict)

        return projects

    async def count_projects_by_filter(self, filters: dict) -> int:
        last_simulation_subq = (
            select(Simulation.started_at)
            .where(Simulation.project_uid == Project.uid)
            .order_by(desc(Simulation.created_at))
            .limit(1)
            .correlate(Project)
            .lateral("last_simulation")
        )

        next_simulation_subq = (
            select(Simulation.scheduled_at)
            .where(Simulation.project_uid == Project.uid)
            .where(Simulation.scheduled_at > func.now())
            .order_by(asc(Simulation.scheduled_at))
            .limit(1)
            .correlate(Project)
            .lateral("next_simulation")
        )

        # Main query for counting
        stmt = (
            select(func.count(Project.id))
            .outerjoin(Basin, Basin.uid == Project.basin_uid)
            .outerjoin(last_simulation_subq, true())
            .outerjoin(next_simulation_subq, true())
            .where(Project.deleted_at.is_(None))
        )

        # Apply filters
        status = filters.get("status")
        if status:
            stmt = stmt.where(Project.status.in_(status))

        basin_uid = filters.get("basin_uid")
        if basin_uid:
            stmt = stmt.where(Project.basin_uid.in_(basin_uid))

        search = filters.get("search")
        if search:
            stmt = stmt.where(Project.name.ilike(f"%{search}%"))

        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def select_projects_option_by_filter(self, filters: dict) -> list[dict]:
        stmt = (
            select(
                Project.id,
                Project.uid,
                Project.name,
                Project.simulation_resolution.label("resolution"),
                Project.methods.label("methods"),
                Project.is_scenario,
                Project.status,
                Project.created_at,
            )
            .where(Project.deleted_at.is_(None))
        )

        # Apply filters
        status = filters.get("status")
        if status:
            stmt = stmt.where(Project.status.in_(status))

        basin_uid = filters.get("basin_uid")
        if basin_uid:
            stmt = stmt.where(Project.basin_uid.in_(basin_uid))

        search = filters.get("search")
        if search:
            stmt = stmt.where(Project.name.ilike(f"%{search}%"))

        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")

        order_column = getattr(Project, order_by, Project.created_at)
        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Project.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Project.uid))

        offset = filters.get("offset")
        if offset is not None:
            stmt = stmt.offset(offset)

        limit = filters.get("limit")
        if limit is not None:
            stmt = stmt.limit(limit)


        result = await self.db.execute(stmt)

        projects = []
        for row in result.all():
            row_dict = dict(row._mapping)
            # Map basin to a nested dictionary
            row_dict["basin"] = {
                "uid": row_dict.pop("basin_uid", None),
                "name": row_dict.pop("basin_name", None),
            }
            projects.append(row_dict)

        return projects

    async def check_project_exists(self, project_uid: uuid.UUID) -> bool:
        result = await self.db.execute(select(Project.uid).where(Project.uid == project_uid).where(Project.deleted_at.is_(None)))
        return result.scalar_one_or_none() is not None

    async def get_organization_uid(self, project_uid: uuid.UUID) -> uuid.UUID | None:
        # Tenant filtered like every query: another organization's project answers None
        result = await self.db.execute(select(Project.organization_uid).where(Project.uid == project_uid, Project.deleted_at.is_(None)))
        return result.scalar_one_or_none()

    async def get_project_for_share(self, project_uid: uuid.UUID) -> Project | None:
        # FOR SHARE: an edit of this project (FOR UPDATE) waits until the caller commits
        result = await self.db.execute(
            select(Project).where(Project.uid == project_uid, Project.deleted_at.is_(None)).with_for_update(read = True)
        )
        return result.scalars().first()

    async def get_by_uid(self, project_uid: uuid.UUID) -> dict | None:
        # Last run of this project's own simulations (baseline + its calibrations), excluding child/scenario projects
        project_calibration_uids = select(Calibration.uid).where(Calibration.project_uid == Project.uid).correlate(Project)
        last_simulation_subq = (
            select(Simulation.started_at)
            .where(
                (Simulation.project_uid == Project.uid) | (Simulation.calibration_uid.in_(project_calibration_uids))
            )
            .where(Simulation.deleted_at.is_(None))
            .order_by(desc(Simulation.created_at))
            .limit(1)
            .correlate(Project)
            .lateral("last_simulation")
        )

        ParentProject = aliased(Project)

        stmt = (
            select(
                Project,
                ParentProject.uid.label("parent_project_uid"),
                ParentProject.name.label("parent_project_name"),
                ParentProject.status.label("parent_project_status"),
                Basin.uid.label("basin_uid"),
                Basin.name.label("basin_name"),
                Basin.country.label("basin_country"),
                Basin.status.label("basin_status"),
                Basin.area_in_m2.label("basin_area_in_m2"),
                ProjectBasinParameter,
                Dataset.uid.label("dataset_uid"),
                Dataset.name.label("dataset_name"),
                Dataset.input_resolution.label("dataset_input_resolution"),
                Dataset.start_date.label("dataset_start_date"),
                Dataset.end_date.label("dataset_end_date"),
                Dataset.status.label("dataset_status"),
                last_simulation_subq.c.started_at.label("last_simulation_run"),
            )
            .outerjoin(ParentProject, ParentProject.uid == Project.parent_project_uid)
            .outerjoin(Basin, Basin.uid == Project.basin_uid)
            .outerjoin(ProjectBasinParameter, ProjectBasinParameter.project_uid == Project.uid)
            .outerjoin(DatasetProjectRelation, DatasetProjectRelation.project_uid == Project.uid)
            .outerjoin(Dataset, Dataset.uid == DatasetProjectRelation.dataset_uid)
            .outerjoin(last_simulation_subq, true())
            .where(Project.uid == project_uid)
            .where(Project.deleted_at.is_(None))
        )

        result = await self.db.execute(stmt)
        row = result.first()

        if not row:
            return None

        project_obj = row.Project
        project_dict = {k: v for k, v in project_obj.__dict__.items() if k != "_sa_instance_state"}

        project_dict["resolution"] = project_obj.simulation_resolution
        project_dict["methods"] = project_obj.methods
        project_dict["last_simulation_run"] = row.last_simulation_run

        if row.parent_project_uid:
            project_dict["parent_project"] = {
                "uid": row.parent_project_uid,
                "name": row.parent_project_name,
                "status": row.parent_project_status,
            }
        else:
            project_dict["parent_project"] = None

        if row.basin_uid:
            project_dict["basin"] = {
                "uid": row.basin_uid,
                "name": row.basin_name,
                "country": row.basin_country,
                "status": row.basin_status,
                "area_in_m2": row.basin_area_in_m2,
            }
        else:
            project_dict["basin"] = None

        # Fetch initial_soil_moisture and initial_groundwater_storage from ProjectMethodParameter
        from decimal import Decimal # Only import for this function

        method_params_stmt = select(ProjectMethodParameter).where(
            ProjectMethodParameter.project_uid == project_obj.uid
        )
        method_params_result = await self.db.execute(method_params_stmt)
        method_params = method_params_result.scalars().all()

        initial_soil_moisture = Decimal(0)
        initial_groundwater_storage = Decimal(0)
        # Method specific parameters, e.g. {"fj-mock": {"groundwater_recession_coeff": 0.85}, "nreca": {"psub": 0.5}}
        method_parameters: dict[str, dict[str, Decimal]] = {}
        for p in method_params:
            method_parameters.setdefault(p.method_name, {})[p.parameter_key] = p.parameter_value
            if p.parameter_key == "initial_soil_moisture":
                initial_soil_moisture = p.parameter_value
            elif p.parameter_key == "initial_groundwater_storage":
                initial_groundwater_storage = p.parameter_value
        project_dict["method_parameters"] = method_parameters

        basin_params = row.ProjectBasinParameter
        project_dict["parameters"] = {
            "infiltration_coefficient": basin_params.infiltration_coefficient if basin_params else None,
            "runoff_coefficient": basin_params.runoff_coefficient if basin_params else None,
            "soil_moisture_capacity": basin_params.soil_moisture_capacity_mm if basin_params else None,
            "baseflow_factor": basin_params.baseflow_factor if basin_params else None,
            "exposed_surface_factor": basin_params.exposed_surface_factor if basin_params else None,
            "soil_heat_flux_density": basin_params.soil_heat_flux_density if basin_params else None,
            "shortcut_constant": basin_params.shortcut_constant if basin_params else None,
            "correction_factor": basin_params.correction_factor if basin_params else None,
            "aerodynamic_roughness_multiplier": basin_params.aerodynamic_roughness_multiplier if basin_params else None,
            "static_buoyancy_constant": basin_params.static_buoyancy_constant if basin_params else None,
            "wind_sensitivity_scaling_factor": basin_params.wind_sensitivity_scaling_factor if basin_params else None,
            "angstrom_regression_constant": basin_params.angstrom_regression_constant if basin_params else None,
            "albedo": basin_params.albedo if basin_params else None,
            "initial_soil_moisture": initial_soil_moisture,
            "initial_groundwater_storage": initial_groundwater_storage,
        }

        if row.dataset_uid:
            project_dict["dataset"] = {
                "uid": row.dataset_uid,
                "name": row.dataset_name,
                "input_resolution": row.dataset_input_resolution,
                "start_date": row.dataset_start_date,
                "end_date": row.dataset_end_date,
                "status": row.dataset_status,
            }
        else:
            project_dict["dataset"] = None

        return project_dict

    async def get_basin_parameters(self, basin_uid: uuid.UUID) -> BasinParameters | None:
        result = await self.db.execute(
            select(BasinParameters)
            .join(Basin, Basin.uid == BasinParameters.basin_uid)
            .where(BasinParameters.basin_uid == basin_uid, BasinParameters.deleted_at.is_(None), Basin.deleted_at.is_(None))
        )
        return result.scalars().first()

    async def get_dataset(self, dataset_uid: uuid.UUID) -> Dataset | None:
        # FOR SHARE: normalization can't flip the dataset to normalized between this read and the caller's commit,
        # so the project status derived from it can't miss the waiting_dataset -> ready promotion
        result = await self.db.execute(
            select(Dataset)
            .where(Dataset.uid == dataset_uid, Dataset.deleted_at.is_(None))
            .with_for_update(read = True)
        )
        return result.scalars().first()

    async def get_project_dataset(self, project_uid: uuid.UUID) -> Dataset | None:
        # Same FOR SHARE lock as get_dataset
        result = await self.db.execute(
            select(Dataset)
            .join(DatasetProjectRelation, DatasetProjectRelation.dataset_uid == Dataset.uid)
            .where(
                DatasetProjectRelation.project_uid == project_uid,
                DatasetProjectRelation.deleted_at.is_(None),
                Dataset.deleted_at.is_(None),
            )
            .with_for_update(read = True, of = Dataset)
        )
        return result.scalars().first()

    async def get_project_for_update(self, uid: uuid.UUID) -> Project | None:
        # Row lock held until commit, so an edit can't race the scheduler, a simulate call or another edit
        result = await self.db.execute(
            select(Project).where(Project.uid == uid, Project.deleted_at.is_(None)).with_for_update()
        )
        return result.scalars().first()

    async def get_project_tree_for_update(self, uid: uuid.UUID) -> list[Project]:
        """The project and every scenario below it, row-locked until commit. Empty when the project doesn't exist."""
        tree = (
            select(Project.uid)
            .where(Project.uid == uid, Project.deleted_at.is_(None))
            .cte(name = "project_tree", recursive = True)
        )
        child = aliased(Project)
        tree = tree.union(
            select(child.uid).where(child.parent_project_uid == tree.c.uid, child.deleted_at.is_(None))
        )
        result = await self.db.execute(
            select(Project).where(Project.uid.in_(select(tree.c.uid))).order_by(Project.id).with_for_update(of = Project)
        )
        return list(result.scalars().all())

    async def soft_delete_projects(self, uids: list[uuid.UUID]) -> None:
        await self.db.execute(
            update(Project)
            .where(Project.uid.in_(uids), Project.deleted_at.is_(None))
            .values(deleted_at = func.now())
        )

    async def get_project_basin_parameter(self, project_uid: uuid.UUID) -> ProjectBasinParameter | None:
        result = await self.db.execute(
            select(ProjectBasinParameter).where(
                ProjectBasinParameter.project_uid == project_uid, ProjectBasinParameter.deleted_at.is_(None)
            )
        )
        return result.scalars().first()

    async def get_initial_storages(self, project_uid: uuid.UUID) -> dict[str, Decimal]:
        # Stored once per method with the same value; any row gives the project's value
        result = await self.db.execute(
            select(ProjectMethodParameter.parameter_key, ProjectMethodParameter.parameter_value)
            .where(ProjectMethodParameter.project_uid == project_uid, ProjectMethodParameter.deleted_at.is_(None))
        )
        return {key: value for key, value in result.all()}

    async def get_ancestor_uids(self, project_uid: uuid.UUID) -> set[uuid.UUID]:
        """The project and every parent above it."""
        ancestors: set[uuid.UUID] = set()
        current: uuid.UUID | None = project_uid
        while current and current not in ancestors:
            ancestors.add(current)
            current = await self.db.scalar(select(Project.parent_project_uid).where(Project.uid == current))
        return ancestors

    def add_method_parameters(self, project_uid: uuid.UUID, methods: list[str], initial_soil_moisture: Decimal, initial_groundwater_storage: Decimal) -> None:
        for method in methods:
            for key, value in (("initial_soil_moisture", initial_soil_moisture), ("initial_groundwater_storage", initial_groundwater_storage)):
                self.db.add(ProjectMethodParameter(
                    uid = uuid.uuid7(),
                    project_uid = project_uid,
                    method_name = method,
                    parameter_key = key,
                    parameter_value = value,
                ))

    async def replace_method_parameters(self, project_uid: uuid.UUID, methods: list[str], initial_soil_moisture: Decimal, initial_groundwater_storage: Decimal) -> None:
        await self.db.execute(delete(ProjectMethodParameter).where(ProjectMethodParameter.project_uid == project_uid))
        self.add_method_parameters(project_uid, methods, initial_soil_moisture, initial_groundwater_storage)

    async def replace_dataset(self, project_uid: uuid.UUID, dataset_uid: uuid.UUID | None) -> None:
        """Link the project to dataset_uid, or unlink it when None."""
        await self.db.execute(delete(DatasetProjectRelation).where(DatasetProjectRelation.project_uid == project_uid))
        if dataset_uid:
            self.db.add(DatasetProjectRelation(uid = uuid.uuid7(), project_uid = project_uid, dataset_uid = dataset_uid))

    async def create_project(self, data: ProjectCreateRequest, basin_params: BasinParameters, status: ProjectStatus) -> Project:
        project_uid = uuid.uuid7()

        project = Project(
            uid = project_uid,
            name = data.name,
            basin_uid = data.basin_id,
            methods = data.methods,
            simulation_resolution = data.resolution,
            parent_project_uid = data.parent_project_id,
            status = status.value,
            is_scenario = data.is_scenario,
        )
        self.db.add(project)
        # The child tables have no ORM relationship to Project, so insert the project row before them
        await self.db.flush()

        params = ProjectBasinParameter(
            uid = uuid.uuid7(),
            project_uid = project_uid,
            infiltration_coefficient = data.infiltration_coefficient,
            runoff_coefficient = data.runoff_coefficient,
            soil_moisture_capacity_mm = data.soil_moisture_capacity,
            baseflow_factor = data.baseflow_factor,
            exposed_surface_factor = data.exposed_surface_factor,
            # ET constants and geo astronomical data are optional, fallback to basin defaults
            **{
                key: getattr(data, key) if getattr(data, key) is not None else getattr(basin_params, key)
                for key in ET_PARAMETER_KEYS
            },
            basin_default_parameters = [key for key in ET_PARAMETER_KEYS if getattr(data, key) is None],
        )
        self.db.add(params)

        self.add_method_parameters(project_uid, data.methods, data.initial_soil_moisture, data.initial_groundwater_storage)

        if data.dataset_id:
            self.db.add(DatasetProjectRelation(uid = uuid.uuid7(), project_uid = project_uid, dataset_uid = data.dataset_id))

        await self.db.flush()
        await self.db.refresh(project)
        return project

    async def flush(self) -> None:
        await self.db.flush()


    async def update(self, uid: uuid.UUID, **kwargs) -> Project | None:
        result = await self.db.execute(select(Project).where(Project.uid == uid))
        project = result.scalars().first()
        if not project:
            return None

        for key, value in kwargs.items():
            if hasattr(project, key):
                if key == 'status' and hasattr(value, 'value'):
                    setattr(project, key, value.value)
                else:
                    setattr(project, key, value)

        await self.db.commit()
        await self.db.refresh(project)
        return project


    # Moving from previously implemented UNION/JOIN query with multiple targeted queries to prevent "Cartesian Explosion".
    # Massive JOINs duplicate parent data for every child row returned over the network (an m*n multiplier effect).
    # For example: 1 project with 50 scenarios (m=50), each having 50 simulations (n=50),
    # would force the database to return 2,500 rows (m * n = 2500) of highly duplicated data.
    # Fetching components individually via IN clauses is significantly faster and more network-efficient.
    async def get_project_structure_components(self, uid: uuid.UUID) -> dict | None:
        root_project = await self.db.scalar(
            select(Project).where(Project.uid == uid, Project.deleted_at.is_(None))
        )
        if not root_project:
            return None

        child_projects = (
            await self.db.scalars(
                select(Project)
                .where(Project.parent_project_uid == uid, Project.deleted_at.is_(None))
                .order_by(Project.created_at.asc())
            )
        ).all()

        project_uids = [root_project.uid] + [cp.uid for cp in child_projects]

        calibrations = (
            await self.db.scalars(
                select(Calibration)
                .where(Calibration.project_uid.in_(project_uids), Calibration.deleted_at.is_(None))
                .order_by(Calibration.created_at.asc())
            )
        ).all()

        stmt = (
            select(Simulation, SimulationMetric)
            .outerjoin(SimulationMetric, Simulation.uid == SimulationMetric.simulation_uid)
            .where(Simulation.project_uid.in_(project_uids), Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.asc())
        )
        simulations_with_metrics = (await self.db.execute(stmt)).all()

        return {
            "root_project": root_project,
            "child_projects": child_projects,
            "calibrations": calibrations,
            "simulations": simulations_with_metrics,
        }


    async def get_project_metrics(self, uid: uuid.UUID) -> dict | None:
        project = await self.db.execute(
            select(Project.uid, Project.name, Project.status).where(Project.uid == uid, Project.deleted_at.is_(None))
        )
        project_row = project.first()
        if not project_row:
            return None

        stmt = (
            select(
                Simulation.uid.label("simulation_uid"),
                Simulation.name.label("simulation_name"),
                SimulationMetric.nse,
                SimulationMetric.rmse,
                SimulationMetric.pbias,
                SimulationMetric.coefficient_of_determination,
                SimulationMetric.method,
                Simulation.created_at,
            )
            .join(SimulationMetric, SimulationMetric.simulation_uid == Simulation.uid)
            .where(
                Simulation.project_uid == uid,
                Simulation.deleted_at.is_(None),
            )
            .order_by(Simulation.created_at.asc(), Simulation.uid.asc())
        )

        metrics = (await self.db.execute(stmt)).all()

        result: dict[str, dict[str, list]] = defaultdict(lambda: {
            "nse": [],
            "rmse": [],
            "pbias": [],
            "coefficient_of_determination": [],
        })

        for row in metrics:
            method_key = row.method or "unknown"
            date_str = row.created_at.strftime("%Y-%m-%d") if row.created_at else None

            base_item = {
                "simulation_uid": row.simulation_uid,
                "simulation_name": row.simulation_name,
                "method": row.method,
                "date": date_str,
            }

            result[method_key]["nse"].append({**base_item, "value": row.nse})
            result[method_key]["rmse"].append({**base_item, "value": row.rmse})
            result[method_key]["pbias"].append({**base_item, "value": row.pbias})
            result[method_key]["coefficient_of_determination"].append({**base_item, "value": row.coefficient_of_determination})

        return {
            "uid": project_row.uid,
            "name": project_row.name,
            "status": project_row.status,
            "metrics": dict(result),
        }

    async def get_project_summary(self) -> dict:
        stmt = (
            select(
                func.count(Project.uid).label("total_projects"),
                func.count(Project.uid).filter(Project.status == ProjectStatus.DRAFT.value).label("total_draft"),
                func.count(Project.uid).filter(Project.status == ProjectStatus.READY.value).label("total_ready_to_run"),
                func.count(Project.uid).filter(Project.status == ProjectStatus.RUNNING.value).label("total_running"),
                func.count(Project.uid).filter(Project.status == ProjectStatus.COMPLETED.value).label("total_completed"),
                func.count(Project.uid).filter(Project.status == ProjectStatus.FAILED.value).label("total_failed")
            )
            .where(Project.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return dict(result.one()._mapping)
