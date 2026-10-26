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
from app.modules.projects.schemas.project_data import ProjectStatus, MethodFilter

from app.shared.schemas import PaginationResponse
from app.shared.utils.string_util import StringUtil

import logging
import math


logger = logging.getLogger(__name__)

class ProjectService:
    def __init__(self, repository: ProjectRepository):
        self.repository = repository

    async def get_all_projects(self, query_params: ProjectFilter) -> tuple[list[ProjectResponse] | list[ProjectOptionResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns
        allowed_order_by = {"created_at", "name", "basin", "lastRun"}
        allowed_order = {"asc", "desc"}

        # Sanitize and set default 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order.lower() in allowed_order else "desc"

        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            "search": query_params.search.strip() if query_params.search else None
        }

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
            limit = query_params.limit if query_params.limit > 0 else 10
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
            safe_filters.pop("limit")
            safe_filters.pop("offset")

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

    async def create_project(self, data: ProjectCreateRequest) -> ProjectCreateResponse:
        # Sanitize free-text string fields (resolution and methods are sanitized by the request schema)
        data.name = data.name.strip()

        # Basin must exist and have default parameters (used for ET constants)
        basin_params = await self.repository.get_basin_parameters(data.basin_id)
        if not basin_params:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("basins.not_found")
            )

        if data.parent_project_id and not await self.repository.check_project_exists(data.parent_project_id):
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.parent_not_found")
            )

        if data.dataset_id:
            dataset_basin_uid = await self.repository.get_dataset_basin_uid(data.dataset_id)
            if not dataset_basin_uid:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = message("datasets.not_found")
                )
            if dataset_basin_uid != data.basin_id:
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = message("projects.dataset_basin_mismatch")
                )

        project = await self.repository.create_project(data, basin_params)
        return ProjectCreateResponse.model_validate(project)

    async def update_project(self, uid: uuid.UUID, data: ProjectUpdateRequest) -> ProjectUpdateResponse:
        # Check if project exists
        project_exists = await self.repository.check_project_exists(uid)
        if not project_exists:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.not_found")
            )

        # Sanitize free-text string fields (strip leading/trailing whitespace)
        data.name = data.name.strip()
        data.resolution = data.resolution.strip()
        if data.methods:
            data.methods = [m.strip() for m in data.methods]

        project = await self.repository.update_project(uid, data)
        return ProjectUpdateResponse.model_validate(project)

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
