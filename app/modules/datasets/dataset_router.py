import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.datasets.dataset_service import DatasetService
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.dataset_timeseries_service import DatasetTimeseriesService

from app.modules.datasets.schemas.dataset_request import DatasetFilter
from app.modules.datasets.schemas.dataset_response import DatasetResponse, DatasetDetailResponse, DatasetSummaryResponse
from app.modules.datasets.schemas.dataset_create import DatasetCreateRequest, DatasetCreateResponse
from app.modules.datasets.schemas.dataset_timeseries import DatasetTimeseriesInputRowRequest, DatasetTimeseriesUploadRequest
from app.shared.schemas import PaginationResponse

router = APIRouter(prefix = "/datasets", tags = ["Dataset"])

from app.modules.basins.basin_repository import BasinRepository

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> DatasetService:
    return DatasetService(
        dataset_repository = DatasetRepository(db),
        basin_repository = BasinRepository(db)
    )

def _get_timeseries_service(db: Annotated[AsyncSession, Depends(get_db)]) -> DatasetTimeseriesService:
    return DatasetTimeseriesService(
        dataset_repository = DatasetRepository(db)
    )

@router.get(
    "/",
    response_model = ApiResponse[list[DatasetResponse]],
    status_code = status.HTTP_200_OK,
)
async def get_all_dataset(
    request: Request,
    query_params: Annotated[DatasetFilter, Depends()],
    service: Annotated[DatasetService, Depends(_get_service)]
):
    datasets, meta = await service.get_all_dataset(query_params)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("dataset.list_success"),
        data = datasets,
        meta = meta
    )


@router.get(
    "/summary",
    response_model = ApiResponse[DatasetSummaryResponse],
    status_code = status.HTTP_200_OK,
)
async def get_dataset_summary(
    service: Annotated[DatasetService, Depends(_get_service)],
):
    summary = await service.get_dataset_summary()
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("datasets.summary_success"),
        data = summary
    )


@router.get(
    "/{uid}",
    response_model = ApiResponse,
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        }
    }
)
async def get_dataset_detail(
    service: Annotated[DatasetService, Depends(_get_service)],
    uid: uuid.UUID
):
    dataset = await service.show_dataset(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("dataset.detail_success"),
        data = dataset
    )


@router.post("/", response_model = ApiResponse[DatasetCreateResponse], status_code = status.HTTP_201_CREATED)
async def create_dataset(
    service: Annotated[DatasetService, Depends(_get_service)],
    data: Annotated[DatasetCreateRequest, File()],  # multipart form: fields + optional file
):
    dataset = await service.create_dataset(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("dataset.created"),
        data = dataset,
    )


@router.patch(
    "/{uid}/upload-timeseries",
    response_model = ApiResponse[DatasetCreateResponse],
    status_code = status.HTTP_200_OK,
    summary = "Upload timeseries file (merge)",
    description = "Rows in the file are inserted or updated; existing rows not in the file are kept.",
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Dataset is queued for, running or finished normalization"
        }
    }
)
async def upload_dataset_timeseries(
    service: Annotated[DatasetTimeseriesService, Depends(_get_timeseries_service)],
    uid: uuid.UUID,
    data: Annotated[DatasetTimeseriesUploadRequest, File()],  # multipart form: required file
):
    dataset = await service.upload_dataset_timeseries(uid, data.file)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("dataset.upload_timeseries_success"),
        data = dataset
    )


@router.put(
    "/{uid}/input-timeseries",
    response_model = ApiResponse[DatasetCreateResponse],
    status_code = status.HTTP_200_OK,
    summary = "Create or replace one timeseries row",
    description = "Upsert keyed by date (and periodIndex for biweekly): an existing row of that period is replaced.",
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Dataset is queued for, running or finished normalization"
        }
    }
)
async def input_dataset_timeseries(
    service: Annotated[DatasetTimeseriesService, Depends(_get_timeseries_service)],
    uid: uuid.UUID,
    data: DatasetTimeseriesInputRowRequest
):
    dataset = await service.input_dataset_timeseries(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("dataset.input_timeseries_success"),
        data = dataset
    )

@router.delete(
    "/{uid}/timeseries/{timeseries_uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    summary = "Delete one timeseries row",
    description = (
        "Inside the dataset range : clears the row's values and marks it `missing`; the row and its input history are kept. "
        "Outside the range : the row is removed."
    ),
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset or timeseries row not found"
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Dataset is queued for, running or finished normalization"
        }
    }
)
async def delete_dataset_timeseries(
    service: Annotated[DatasetTimeseriesService, Depends(_get_timeseries_service)],
    uid: uuid.UUID,
    timeseries_uid: uuid.UUID,
):
    await service.delete_dataset_timeseries(uid, timeseries_uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("datasets.timeseries_deleted"),
        data = None
    )


@router.post(
    "/{uid}/normalize",
    response_model = ApiResponse,
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        },
        status.HTTP_400_BAD_REQUEST: {
            "model": ApiError,
            "description": "Dataset is not in a valid state"
        }
    }
)
async def normalize_dataset(
    service: Annotated[DatasetService, Depends(_get_service)],
    uid: uuid.UUID,
    background_tasks: BackgroundTasks
):
    await service.trigger_normalization_on_demand(uid, background_tasks)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("dataset.normalize_enqueued", default="Normalization process enqueued successfully"),
        data = None
    )
