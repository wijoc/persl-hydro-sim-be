from fastapi import HTTPException, status

import uuid
from datetime import datetime
from decimal import Decimal

from app.core.message_i18n import message

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.schemas.project_requests import ProjectFilter
from app.modules.projects.schemas.project_responses import (
    ProjectResponse,
    ProjectListResponse,
    ProjectOptionResponse,
    ProjectDetailResponse,
    ProjectDetailStructuredResponse,
    ProjectDetailMetricResponse,
    ProjectSummaryResponse
)
from app.modules.projects.schemas.project_create import ProjectCreateRequest, ProjectCreateResponse
from app.modules.projects.schemas.project_update import ProjectUpdateRequest, ProjectUpdateResponse
from app.modules.projects.schemas.project_data import ProjectStatus, MethodFilter, OutputResolution, ET_PARAMETER_KEYS
from app.modules.datasets.schemas.dataset_data import DatasetStatus, InputResolution
from app.models.dataset import Dataset

from app.shared.schemas import PaginationResponse
from app.shared.utils.string_util import StringUtil

import logging
import math


logger = logging.getLogger(__name__)

class ProjectService:
    def __init__(self, repository: ProjectRepository):
        self.repository = repository

    # Statuses whose project hasn't run yet (or whose run failed): nothing depends on the stored parameters
    EDITABLE_STATUSES = (ProjectStatus.DRAFT.value, ProjectStatus.WAITING_DATASET.value, ProjectStatus.FAILED.value)

    # Request field -> ProjectBasinParameter column
    _BASIN_PARAMETER_FIELDS = {
        "infiltration_coefficient": "infiltration_coefficient",
        "runoff_coefficient": "runoff_coefficient",
        "soil_moisture_capacity": "soil_moisture_capacity_mm",
        "baseflow_factor": "baseflow_factor",
        "exposed_surface_factor": "exposed_surface_factor",
        **{key: key for key in ET_PARAMETER_KEYS},
    }

    # Request field -> Project column
    _PROJECT_FIELDS = {
        "name": "name",
        "is_scenario": "is_scenario",
        "parent_project_id": "parent_project_uid",
        "resolution": "simulation_resolution",
        "methods": "methods",
        "basin_id": "basin_uid",
    }

    _INITIAL_STORAGE_FIELDS = ("initial_soil_moisture", "initial_groundwater_storage")

    async def get_all_projects(self, query_params: ProjectFilter) -> tuple[list[ProjectResponse] | list[ProjectOptionResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns
        allowed_order_by = {"created_at", "name", "basin", "lastRun"}
        allowed_order = {"asc", "desc"}

        # Sanitize and set default 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order.lower() in allowed_order else "desc"

        safe_filters = {
            "order": order,
            "order_by": order_by,
            "search": query_params.search.strip() if query_params.search else None
        }

        if query_params.limit != -1:
            safe_filters["limit"] = query_params.limit
            safe_filters["offset"] = query_params.offset

        # prepare status filter
        if status_filters := StringUtil.get_valid_enum_values(query_params.status, ProjectStatus):
            safe_filters["status"] = status_filters

        # prepare basin filter
        if query_params.basin:
            safe_filters["basin_uid"] = [b.strip() for b in query_params.basin.split(",") if b.strip()]

        # Sanitize filter view
        allowed_view = {'overview', 'option'}
        view = query_params.view if query_params.view in allowed_view else 'overview'

        if view == 'overview':
            # Get project row-data
            projects_data = await self.repository.select_projects_with_last_run_by_filter(safe_filters)
            projects = [ProjectResponse.model_validate(project) for project in projects_data]

            # Get total rows
            total_results = await self.repository.count_projects_by_filter(safe_filters)

            # Pagination calculation
            limit = query_params.limit if query_params.limit > 0 else max(total_results, 1)
            total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
            current_page = query_params.page

            meta = PaginationResponse(
                page = current_page,
                page_size = limit,
                total_pages = total_pages,
                total_results = total_results
            )
            return projects, meta
        else:
            # Remove limit and offset if view is option
            safe_filters.pop("limit", None)
            safe_filters.pop("offset", None)

            projects_data = await self.repository.select_projects_option_by_filter(safe_filters)
            return [ProjectOptionResponse.model_validate(project) for project in projects_data], None

    async def show_project(self, uid: uuid.UUID) -> ProjectDetailResponse:
        project = await self.repository.get_by_uid(uid)
        if not project:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.not_found")
            )
        return ProjectDetailResponse.model_validate(project)

    @staticmethod
    def _status_for_dataset(dataset: Dataset | None) -> ProjectStatus:
        """Project status from its dataset; basin, methods and parameters are already enforced by the request checks.

        A normalized dataset always has data for the project resolution (checked by _check_dataset).
        """
        if dataset is None:
            return ProjectStatus.DRAFT
        if dataset.status == DatasetStatus.NORMALIZED.value:
            return ProjectStatus.READY
        return ProjectStatus.WAITING_DATASET

    @staticmethod
    def _check_dataset(dataset: Dataset | None, basin_uid: uuid.UUID, resolution: str) -> None:
        if not dataset:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("datasets.not_found"))
        if dataset.basin_uid != basin_uid:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("projects.dataset_basin_mismatch"))
        # Normalization only aggregates up: a monthly dataset has no biweekly data
        if resolution == OutputResolution.BIWEEKLY.value and dataset.input_resolution == InputResolution.MONTHLY.value:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("projects.dataset_resolution_mismatch"))

    async def create_project(self, data: ProjectCreateRequest) -> ProjectCreateResponse:
        # Sanitize free-text string fields (resolution and methods are sanitized by the request schema)
        data.name = data.name.strip()

        if data.parent_project_id:
            parent = await self.repository.get_project_for_share(data.parent_project_id)
            if not parent:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = message("projects.parent_not_found")
                )
            # A scenario runs on its parent's basin and dataset; the incoming values are ignored
            if data.is_scenario:
                parent_dataset = await self.repository.get_project_dataset(parent.uid)
                data.basin_id = parent.basin_uid
                data.dataset_id = parent_dataset.uid if parent_dataset else None

        # Basin must exist and have default parameters (used for ET constants)
        basin_params = await self.repository.get_basin_parameters(data.basin_id)
        if not basin_params:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("basins.not_found")
            )

        dataset = None
        if data.dataset_id:
            dataset = await self.repository.get_dataset(data.dataset_id)
            self._check_dataset(dataset, data.basin_id, data.resolution)

        project = await self.repository.create_project(data, basin_params, self._status_for_dataset(dataset))
        return ProjectCreateResponse.model_validate(project)

    async def update_project(self, uid: uuid.UUID, data: ProjectUpdateRequest) -> ProjectUpdateResponse:
        """Edit a project that hasn't run yet; the status is then derived from its dataset again.

        draft / waiting_dataset / failed: every field. Anything else: 409.
        A field sent with its stored value counts as unchanged.
        """
        project = await self.repository.get_project_for_update(uid)
        if not project:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("projects.not_found"))
        if project.status not in self.EDITABLE_STATUSES:
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("projects.edit_locked"))

        params = await self.repository.get_project_basin_parameter(uid)
        storages = await self.repository.get_initial_storages(uid)
        dataset = await self.repository.get_project_dataset(uid)

        defaults = list(params.basin_default_parameters or [])
        current = {
            **{field: getattr(project, column) for field, column in self._PROJECT_FIELDS.items()},
            **{field: getattr(params, column) for field, column in self._BASIN_PARAMETER_FIELDS.items()},
            # An ET constant on the basin default reads as null, so sending a value pins it and null on a pinned one resets it
            **{key: None for key in defaults},
            **{field: storages.get(field) for field in self._INITIAL_STORAGE_FIELDS},
            "dataset_id": dataset.uid if dataset else None,
        }
        changes = {field: value for field, value in data.sent().items() if value != current[field]}
        result = {**current, **changes}

        new_basin_params = None
        if "basin_id" in changes:
            new_basin_params = await self.repository.get_basin_parameters(changes["basin_id"])
            if not new_basin_params:
                raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("basins.not_found"))

        if changes.get("parent_project_id"):
            if not await self.repository.check_project_exists(changes["parent_project_id"]):
                raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("projects.parent_not_found"))
            # The project itself or one of its descendants can't become its parent
            if uid in await self.repository.get_ancestor_uids(changes["parent_project_id"]):
                raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("projects.parent_cycle"))
        if result["is_scenario"] and not result["parent_project_id"]:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("projects.scenario_parent_required"))

        if "dataset_id" in changes:
            # null unlinks the dataset
            dataset = await self.repository.get_dataset(changes["dataset_id"]) if changes["dataset_id"] else None
            if changes["dataset_id"] and not dataset:
                raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("datasets.not_found"))
        if dataset and changes.keys() & {"dataset_id", "basin_id", "resolution"}:
            self._check_dataset(dataset, result["basin_id"], result["resolution"])

        if changes.keys() & {"initial_soil_moisture", "soil_moisture_capacity"} and result["initial_soil_moisture"] > result["soil_moisture_capacity"]:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("projects.soil_moisture_above_capacity"))

        for field, column in self._PROJECT_FIELDS.items():
            if field in changes:
                setattr(project, column, changes[field])

        cleared = [key for key in ET_PARAMETER_KEYS if key in changes and changes[key] is None]
        for field, column in self._BASIN_PARAMETER_FIELDS.items():
            if field in changes and changes[field] is not None:
                setattr(params, column, changes[field])
                if field in defaults:
                    defaults.remove(field)
        defaults += cleared
        # ET constants on the basin default: the cleared ones, and all of them when the basin changed
        refill = defaults if new_basin_params else cleared
        if refill:
            basin_params = new_basin_params or await self.repository.get_basin_parameters(project.basin_uid)
            for key in refill:
                setattr(params, key, getattr(basin_params, key) if basin_params else None)
        params.basin_default_parameters = defaults

        if changes.keys() & {"methods", *self._INITIAL_STORAGE_FIELDS}:
            await self.repository.replace_method_parameters(
                uid, result["methods"], result["initial_soil_moisture"], result["initial_groundwater_storage"]
            )
        if "dataset_id" in changes:
            await self.repository.replace_dataset(uid, changes["dataset_id"])

        project.status = self._status_for_dataset(dataset).value
        await self.repository.flush()
        return ProjectUpdateResponse(uid = project.uid, name = project.name, status = project.status)

    async def delete_project(self, uid: uuid.UUID) -> None:
        """Soft delete the project together with its scenarios; refused while any of them is running."""
        projects = await self.repository.get_project_tree_for_update(uid)
        if not projects:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("projects.not_found"))
        if any(project.status == ProjectStatus.RUNNING.value for project in projects):
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("projects.delete_locked"))
        await self.repository.soft_delete_projects([project.uid for project in projects])

    async def show_structured_project(self, uid: uuid.UUID) -> ProjectDetailStructuredResponse:
        data = await self.repository.get_project_structure_components(uid)
        if not data or not data["root_project"]:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.not_found")
            )

        root_project = data["root_project"]
        child_projects = data["child_projects"]
        calibrations = data["calibrations"]
        simulations = data["simulations"]

        calibrations_map = {cal.uid: cal for cal in calibrations}
        child_projects_map = {cp.uid: cp for cp in child_projects}

        # Group simulations under calibrations or direct projects
        calibration_simulations: dict[uuid.UUID, list[dict]] = {}
        project_direct_simulations: dict[uuid.UUID, list[dict]] = {}

        # Simulation is joined with one metric row per method (fj-mock, nreca), group the metrics per simulation
        simulation_metrics: dict[uuid.UUID, tuple] = {}
        for sim, metric in simulations:
            if sim.uid not in simulation_metrics:
                simulation_metrics[sim.uid] = (sim, {})
            if metric:
                simulation_metrics[sim.uid][1][metric.method] = metric

        method_labels = {
            MethodFilter.FJ_MOCK.value: "FJ Mock",
            MethodFilter.NRECA.value: "NRECA",
        }

        for sim, metrics in simulation_metrics.values():
            if sim.calibration_uid and sim.calibration_uid in calibrations_map:
                sim_name = f"{calibrations_map[sim.calibration_uid].name} Simulation"
            elif sim.project_uid != uid and sim.project_uid in child_projects_map:
                sim_name = f"{child_projects_map[sim.project_uid].name} Simulation"
            elif sim.project_uid == uid:
                sim_name = "Baseline Simulation"
            else:
                sim_name = "Simulation"

            sim_node = {
                "uid": sim.uid,
                "name": sim_name,
                "type": "simulation",
                "status": sim.status,
                "methods": sim.methods if sim.methods else [],
                "metrics": metrics,
                "date": sim.created_at.strftime("%d %b %Y") if sim.created_at else None,
                "has_child": False,
                "child": []
            }

            # Multi method simulation is split into one node per method, e.g. "Baseline Simulation (FJ Mock)" and "Baseline Simulation (NRECA)"
            sim_nodes = [sim_node]
            if len(sim_node["methods"]) > 1:
                sim_nodes = [
                    {
                        **sim_node,
                        "name": f"{sim_name} ({method_labels.get(method, method)})",
                        "methods": [method],
                        "metrics": {method: metrics[method]} if method in metrics else {},
                    }
                    for method in sim_node["methods"]
                ]

            if sim.calibration_uid:
                calibration_simulations.setdefault(sim.calibration_uid, []).extend(sim_nodes)
            else:
                project_direct_simulations.setdefault(sim.project_uid, []).extend(sim_nodes)

        # Group calibrations by project_uid
        project_calibrations: dict[uuid.UUID, list[dict]] = {}
        for calibration in calibrations:
            child_sims = calibration_simulations.get(calibration.uid, [])
            cal_node = {
                "uid": calibration.uid,
                "name": calibration.name,
                "type": "calibration",
                "status": None,
                "methods": [],
                "date": None,
                "has_child": len(child_sims) > 0,
                "child": child_sims
            }
            project_calibrations.setdefault(calibration.project_uid, []).append(cal_node)

        # Build scenario nodes (child projects)
        scenario_nodes = []
        for cp in child_projects:
            direct_sims = project_direct_simulations.get(cp.uid, [])
            calibration_nodes = project_calibrations.get(cp.uid, [])
            cp_children = direct_sims + calibration_nodes

            scenario_node = {
                "uid": cp.uid,
                "name": cp.name,
                "type": "scenario" if cp.is_scenario else "project",
                "status": cp.status,
                "methods": cp.methods if cp.methods else [],
                "date": None,
                "has_child": len(cp_children) > 0,
                "child": cp_children
            }
            scenario_nodes.append(scenario_node)

        # Build root project node
        root_direct_simulations = project_direct_simulations.get(root_project.uid, [])
        root_calibration_nodes = project_calibrations.get(root_project.uid, [])
        root_children = root_direct_simulations + root_calibration_nodes + scenario_nodes

        root_node = {
            "uid": root_project.uid,
            "name": root_project.name,
            "type": "project",
            "status": root_project.status,
            "methods": root_project.methods if root_project.methods else [],
            "date": None,
            "has_child": len(root_children) > 0,
            "child": root_children
        }

        return ProjectDetailStructuredResponse.model_validate(root_node)

    async def show_metric_project(self, uid: uuid.UUID) -> ProjectDetailMetricResponse:
        data = await self.repository.get_project_metrics(uid)
        if data is None:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.not_found")
            )

        return ProjectDetailMetricResponse.model_validate(data)

    async def get_project_summary(self) -> ProjectSummaryResponse:
        summary = await self.repository.get_project_summary()
        return ProjectSummaryResponse.model_validate(summary)
