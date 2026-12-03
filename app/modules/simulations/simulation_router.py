import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status, BackgroundTasks
from app.dependencies.auth import require_permission
from app.core.permissions import PROJECT_READ, SIMULATION_RUN
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiResponse, ApiError, ApiNotFound
from app.dependencies.database import get_db

from app.modules.projects.project_repository import ProjectRepository
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.basins.basin_repository import BasinRepository
from app.modules.datasets.hydrology_service import HydrologyService
from app.modules.simulations.simulation_service import SimulationService
from app.modules.simulations.schemas.simulation_request import SimulationCompareFilter
from app.modules.simulations.schemas.simulation_response import SimulationDischargeResponse

router = APIRouter(prefix = "/simulations", tags = ["Simulations"])


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> SimulationService:
    project_repository = ProjectRepository(db)
    dataset_repository = DatasetRepository(db)
    simulation_repository = SimulationRepository(db)
    basin_repository = BasinRepository(db)
    hydrology_service = HydrologyService(project_repository, dataset_repository, basin_repository)
    return SimulationService(
        project_repository = project_repository,
        dataset_repository = dataset_repository,
        simulation_repository = simulation_repository,
        hydrology_service = hydrology_service
    )


@router.post(
    "/{project_uid}",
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
async def simulate_project_on_demand(
    service: Annotated[SimulationService, Depends(_get_service)],
    project_uid: uuid.UUID,
    background_tasks: BackgroundTasks
) -> ApiResponse[None]:
    await service.trigger_simulation_on_demand(project_uid, background_tasks)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.enqueued", default = "Simulation process enqueued successfully"),
        data = None
    )


@router.post(
    "/projects/{project_uid}",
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
async def simulate_project_by_project_uid(
    service: Annotated[SimulationService, Depends(_get_service)],
    project_uid: uuid.UUID,
    background_tasks: BackgroundTasks
) -> ApiResponse[None]:
    await service.trigger_simulation_on_demand(project_uid, background_tasks)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.enqueued", default = "Simulation process enqueued successfully"),
        data = None
    )

# Static paths must be declared before "/{simulation_uid}", otherwise "compare" is parsed as a uid
@router.get(
    "/compare",
    response_model = ApiResponse[list[SimulationDischargeResponse]],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Simulation is not completed or simulations have different resolutions",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Simulation, project, baseline, or calibration simulation not found",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Required parameter for the comparison method is missing",
        },
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_simulation_comparison(
    service: Annotated[SimulationService, Depends(_get_service)],
    filters: Annotated[SimulationCompareFilter, Query()],
) -> ApiResponse[list[SimulationDischargeResponse]]:
    comparison = await service.get_simulation_comparison(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.comparison_success"),
        data = comparison
    )


@router.get(
    "/{simulation_uid}",
    response_model = ApiResponse[SimulationDischargeResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Simulation not found",
        },
    },
    dependencies = [Depends(require_permission(PROJECT_READ))],
)
async def get_simulation_discharges(
    service: Annotated[SimulationService, Depends(_get_service)],
    simulation_uid: uuid.UUID
) -> ApiResponse[SimulationDischargeResponse]:
    discharges = await service.get_simulation_discharges(simulation_uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("simulations.discharge_success"),
        data = discharges
    )
