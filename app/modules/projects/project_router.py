import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status, Request, BackgroundTasks
from app.dependencies.auth import require_permission
from app.core.permissions import PROJECT_CREATE, PROJECT_DELETE, PROJECT_EDIT, PROJECT_READ, SIMULATION_RUN
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.projects.schemas import *
from app.modules.projects.schemas.project_requests import ProjectFilter, ProjectFilterOptionsRequest
from app.modules.projects.schemas.project_responses import (
    ProjectResponse,
    ProjectListResponse,
    ProjectOptionResponse,
    ProjectFilterResponse,
    ProjectDetailMetricResponse,
    ProjectDetailStructuredResponse,
    ProjectSummaryResponse,
)
from app.modules.projects.schemas.project_data import MethodFilter, OutputResolution
from app.modules.projects.schemas.project_create import ProjectCreateRequest, ProjectCreateResponse

from app.modules.projects.schemas.calibration_request import CalibrationCreateRequest, CalibrationFilter
from app.modules.projects.schemas.calibration_response import CalibrationCreateResponse

from app.modules.simulations.schemas.simulation_response import SimulationDischargeResponse

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.project_service import ProjectService
from app.modules.projects.calibration_repository import CalibrationRepository
from app.modules.projects.calibration_service import CalibrationService

router = APIRouter(prefix = "/projects", tags=["Projects"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> ProjectService:
    return ProjectService(repository = ProjectRepository(db))

def _get_calibration_service(db: Annotated[AsyncSession, Depends(get_db)]) -> CalibrationService:
    return CalibrationService(
        repository=CalibrationRepository(db),
        project_repository=ProjectRepository(db)
    )

def _get_simulation_service(db: Annotated[AsyncSession, Depends(get_db)]):
    from app.modules.datasets.dataset_repository import DatasetRepository
    from app.modules.simulations.simulation_repository import SimulationRepository
    from app.modules.basins.basin_repository import BasinRepository
    from app.modules.datasets.hydrology_service import HydrologyService
    from app.modules.simulations.simulation_service import SimulationService

    project_repo = ProjectRepository(db)
    dataset_repo = DatasetRepository(db)
    sim_repo = SimulationRepository(db)
    basin_repo = BasinRepository(db)
    hydro_service = HydrologyService(project_repo, dataset_repo, basin_repo)
    return SimulationService(
        project_repository = project_repo,
        dataset_repository = dataset_repo,
        simulation_repository = sim_repo,
        hydrology_service = hydro_service
    )


@router.get(
    "/",
    response_model = ApiResponse[list[ProjectResponse] | list[ProjectOptionResponse]],
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def list_projects(
    request: Request,
    service: Annotated[ProjectService, Depends(_get_service)],
    filters: Annotated[ProjectFilter, Depends()]
):
    # Manually extract status to support multiple query params, and handle both :
    # status=a&status=b, or
    # status[]=a&status[]=b
    statuses = request.query_params.getlist("status") + request.query_params.getlist("status[]")
    if statuses:
        filters.status = ",".join(statuses)

    projects, meta = await service.get_all_projects(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.list_success"),
        data = projects,
        meta = meta
    )


@router.post(
    "/",
    response_model = ApiResponse[ProjectCreateResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Dataset does not belong to the selected basin, or a monthly dataset for a biweekly project",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Basin, parent project, or dataset not found",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
    },
    dependencies = [Depends(require_permission(PROJECT_CREATE))],
)
async def create_project(
    service: Annotated[ProjectService, Depends(_get_service)],
    data: ProjectCreateRequest,
):
    project = await service.create_project(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("projects.created"),
        data = project,
    )


@router.get(
    "/filter",
    response_model = ApiResponse[ProjectFilterResponse],
    response_model_exclude_none = True,
    summary = "Get Project Filter Options",
    responses = {
        200: {"description": "Project filter options retrieved successfully"}
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_filter_options(
    request_query: Annotated[ProjectFilterOptionsRequest, Depends()]
):
    method_options = None
    resolution_options = None

    req_type = request_query.type.strip() if request_query.type and request_query.type.strip() else "all"
    if req_type not in ["all", "method", "resolution"]:
        req_type = "all"

    if req_type in ["all", "method"]:
        method_options = {
            MethodFilter.FJ_MOCK.value: "FJ Mock",
            MethodFilter.NRECA.value: "NRECA"
        }

    if req_type in ["all", "resolution"]:
        resolution_options = {
            OutputResolution.BIWEEKLY.value: "Biweekly",
            OutputResolution.MONTHLY.value: "Monthly"
        }

    filter_data = ProjectFilterResponse(
        method=method_options,
        resolution=resolution_options
    )

    return ApiResponse(
        status=status.HTTP_200_OK,
        success=True,
        message=message("projects.filter_success"),
        data=filter_data
    )


@router.get(
    "/summary",
    response_model = ApiResponse[ProjectSummaryResponse],
    status_code = status.HTTP_200_OK,
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_summary(
    service: Annotated[ProjectService, Depends(_get_service)],
):
    summary = await service.get_project_summary()
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.summary_success"),
        data = summary
    )


# Must stay above "/{uid}" so "summary" isn't parsed as a uid
@router.get(
    "/{uid}",
    response_model = ApiResponse,
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_detail(
    service: Annotated[ProjectService, Depends(_get_service)],
    uid: uuid.UUID
):
    project = await service.show_project(uid)
    return ApiResponse(
        status = 200,
        success = True,
        message = message("projects.detail_success"),
        data = project
    )


@router.patch(
    "/{uid}",
    response_model = ApiResponse[ProjectUpdateResponse],
    status_code = status.HTTP_200_OK,
    summary = "Edit a project",
    description = (
        "JSON body, every field optional, same names as create; `status` can't be sent. "
        "Only `draft`, `waiting_dataset` and `failed` projects can be edited. After the edit the status is set from the dataset: "
        "no dataset `draft`, dataset not normalized `waiting_dataset`, dataset normalized `ready` (the scheduler can then run it)."
    ),
    responses = {
        status.HTTP_400_BAD_REQUEST: {"model": ApiError, "description": "Dataset basin or resolution mismatch, parent cycle, scenario without parent, soil moisture above capacity"},
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Project, basin, parent project or dataset not found"},
        status.HTTP_409_CONFLICT: {"model": ApiError, "description": "Project is ready, running, completed or archived"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Unknown field or invalid value"},
    },
    dependencies = [Depends(require_permission(PROJECT_EDIT))],
)
async def update_project(
    service: Annotated[ProjectService, Depends(_get_service)],
    uid: uuid.UUID,
    data: ProjectUpdateRequest,
):
    project = await service.update_project(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.updated"),
        data = project,
    )


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    summary = "Delete a project",
    description = "Soft delete: the project and all its scenarios get `deleted_at` set and disappear from every read. Refused while any of them is `running`.",
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Project not found"},
        status.HTTP_409_CONFLICT: {"model": ApiError, "description": "Project or one of its scenarios is running"},
    },
    dependencies = [Depends(require_permission(PROJECT_DELETE))],
)
async def delete_project(
    service: Annotated[ProjectService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_project(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.deleted"),
        data = None,
    )


@router.get(
    "/{uid}/structured",
    response_model = ApiResponse[ProjectDetailStructuredResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_detail_structured(
    service: Annotated[ProjectService, Depends(_get_service)],
    uid: uuid.UUID
):
    project = await service.show_structured_project(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.detail_success"),
        data = project
    )


@router.get(
    "/{uid}/metrics",
    response_model = ApiResponse[ProjectDetailMetricResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_detail_metrics(service: Annotated[ProjectService, Depends(_get_service)], uid: uuid.UUID):
    project = await service.show_metric_project(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.detail_success"),
        data = project
    )


@router.get(
    "/{uid}/simulation",
    response_model = ApiResponse[SimulationDischargeResponse],
    response_model_exclude = {"data": {"metrics", "parameters"}},
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found or project has no completed baseline simulation",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_project_discharges(
    service: Annotated[Any, Depends(_get_simulation_service)],
    uid: uuid.UUID
):
    discharges = await service.get_project_discharges(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.discharge_success"),
        data = discharges
    )


@router.post(
    "/{uid}/simulate",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Project is not in a ready state or simulation is already running",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        },
    },
    dependencies = [Depends(require_permission(SIMULATION_RUN))],
)
async def simulate_project(
    service: Annotated[Any, Depends(_get_simulation_service)],
    uid: uuid.UUID,
    background_tasks: BackgroundTasks
) -> ApiResponse[None]:
    await service.trigger_simulation_on_demand(uid, background_tasks)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.enqueued", default = "Simulation process enqueued successfully"),
        data = None
    )


@router.post(
    "/{uid}/calibrations",
    response_model = ApiResponse[CalibrationCreateResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "No parameter differs from the current project parameters",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
    },
    dependencies = [Depends(require_permission(SIMULATION_RUN))],
)
async def create_calibration(
    service: Annotated[CalibrationService, Depends(_get_calibration_service)],
    uid: uuid.UUID,
    data: CalibrationCreateRequest,
):
    calibration = await service.create_calibration(uid, data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("projects.calibration.created"),
        data = calibration,
    )


@router.get(
    "/{uid}/calibrations",
    response_model = ApiResponse[list[CalibrationListResponse]],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def list_calibration(
    service: Annotated[CalibrationService, Depends(_get_calibration_service)],
    uid: uuid.UUID,
    filters: Annotated[CalibrationFilter, Depends()]
):
    calibrations, meta = await service.get_all_calibrations(uid, filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("projects.calibration.list"),
        data = calibrations,
        meta = meta
    )


@router.post(
    "/{uid}/calibrations/{calibration_uid}/simulate",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Calibration is not in a ready state, already completed, or simulation is already running",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Calibration not found",
        },
    },
    dependencies = [Depends(require_permission(SIMULATION_RUN))],
)
async def simulate_calibration(
    service: Annotated[Any, Depends(_get_simulation_service)],
    uid: uuid.UUID,
    calibration_uid: uuid.UUID,
    background_tasks: BackgroundTasks
) -> ApiResponse[None]:
    await service.trigger_calibration_simulation_on_demand(uid, calibration_uid, background_tasks)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.enqueued", default = "Simulation process enqueued successfully"),
        data = None
    )


@router.get(
    "/{uid}/calibrations/{calibration_uid}/simulation",
    response_model = ApiResponse[SimulationDischargeResponse],
    response_model_exclude = {"data": {"metrics"}},
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Calibration simulation is not completed yet",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Project not found, calibration not found in project, or calibration has no completed simulation",
        }
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_calibration_discharges(
    service: Annotated[Any, Depends(_get_simulation_service)],
    uid: uuid.UUID,
    calibration_uid: uuid.UUID
):
    discharges = await service.get_calibration_discharges(uid, calibration_uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.discharge_success"),
        data = discharges
    )
