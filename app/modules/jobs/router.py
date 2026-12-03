from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, Query, status
from app.dependencies.auth import require_superadmin
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas.api_response import ApiResponse, ApiError, ApiNotFound
from app.core.task_manager import WorkerStatus
from app.dependencies.database import get_db
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.jobs.schemas import JobResponse, StartJobRequest
from app.modules.jobs.service import JobService
from app.modules.projects.project_repository import ProjectRepository
from app.modules.simulations.simulation_repository import SimulationRepository

router = APIRouter(prefix = "/jobs", tags = ["Jobs"], dependencies = [Depends(require_superadmin)])


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> JobService:
    project_repository = ProjectRepository(db)
    dataset_repository = DatasetRepository(db)
    simulation_repository = SimulationRepository(db)
    return JobService(
        project_repository = project_repository,
        dataset_repository = dataset_repository,
        simulation_repository = simulation_repository,
    )


@router.get(
    "",
    response_model = ApiResponse[list[JobResponse]],
    status_code = status.HTTP_200_OK,
)
async def list_jobs(
    service: Annotated[JobService, Depends(_get_service)],
    worker_status: Annotated[WorkerStatus | None, Query(alias = "status")] = None,
    job_type: Annotated[str | None, Query()] = None,
) -> ApiResponse[list[JobResponse]]:
    jobs = service.list_jobs(status_filter = worker_status, job_type = job_type)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Jobs retrieved successfully",
        data = jobs,
    )


@router.get(
    "/{job_id}",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Job not found",
        },
    },
)
async def get_job_by_id(
    job_id: uuid.UUID,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = service.get_job(job_id)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Job details retrieved successfully",
        data = job,
    )


@router.post(
    "/start",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Target is not ready or job already active",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Target entity not found",
        },
    },
)
async def start_job(
    request: StartJobRequest,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = await service.start_job(job_type = request.job_type, target_uid = request.target_uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = f"{request.job_type.value.capitalize()} job started successfully",
        data = job,
    )


@router.post(
    "/{job_id}/pause",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Job cannot be paused",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Job not found",
        },
    },
)
async def pause_job(
    job_id: uuid.UUID,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = service.pause_job(job_id)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Job paused successfully",
        data = job,
    )


@router.post(
    "/{job_id}/resume",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Job cannot be resumed",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Job not found",
        },
    },
)
async def resume_job(
    job_id: uuid.UUID,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = service.resume_job(job_id)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Job resumed successfully",
        data = job,
    )


@router.post(
    "/{job_id}/start",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Job cannot be resumed",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Job not found",
        },
    },
)
async def start_paused_job(
    job_id: uuid.UUID,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = service.resume_job(job_id)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Job resumed successfully",
        data = job,
    )


@router.post(
    "/{job_id}/stop",
    response_model = ApiResponse[JobResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Job cannot be stopped",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Job not found",
        },
    },
)
async def stop_job(
    job_id: uuid.UUID,
    service: Annotated[JobService, Depends(_get_service)],
) -> ApiResponse[JobResponse]:
    job = service.stop_job(job_id)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = "Stop signal sent to job successfully",
        data = job,
    )
