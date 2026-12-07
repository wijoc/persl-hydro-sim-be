import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request, UploadFile, File, BackgroundTasks
from app.dependencies.auth import require_permission
from app.core.permissions import DATASET_CREATE, DATASET_DELETE, DATASET_EDIT, DATASET_READ
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.datasets.dataset_service import DatasetService
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.dataset_timeseries_service import DatasetTimeseriesService

from app.modules.datasets.schemas.dataset_request import DatasetFilter
from app.modules.datasets.schemas.dataset_data import DatasetStatus
from app.modules.datasets.schemas.dataset_response import DatasetResponse, DatasetDetailResponse, DatasetSummaryResponse
from app.modules.datasets.schemas.dataset_create import DatasetCreateRequest, DatasetBaseResponse, DatasetCreateResponse, DatasetDuplicateRequest, DatasetValidateResponse, DatasetUpdateRequest, DatasetUpdateResponse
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
    dependencies = [Depends(require_permission(DATASET_READ))],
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
    dependencies = [Depends(require_permission(DATASET_READ))],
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
    },
    dependencies = [Depends(require_permission(DATASET_READ))],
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


@router.post("/", response_model = ApiResponse[DatasetCreateResponse], status_code = status.HTTP_201_CREATED, dependencies = [Depends(require_permission(DATASET_CREATE))])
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
    "/{uid}",
    response_model = ApiResponse[DatasetUpdateResponse],
    status_code = status.HTTP_200_OK,
    summary = "Edit a dataset",
    description = (
        "JSON body, every field optional, same names as create. Fields applied per status; any other field sent is ignored: "
        "`draft`: all fields. Changing `resolution` deletes every timeseries row; changing `startDate`/`endDate` "
        "deletes the rows outside the new range. Stays `draft`. "
        "`invalid` / `normalization-error`: `name`, `basinId`, `normalizationMode`; changing the basin or mode puts it back in `draft`. "
        "`valid`: `name` only. "
        "An edit never queues the dataset: run validate (and normalize in manual mode) afterwards."
    ),
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Dataset not found"},
        status.HTTP_409_CONFLICT: {"model": ApiError, "description": "Dataset is queued for, running or finished normalization"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Unknown field, invalid value, basin not found or date range outside 1 to 10 whole years"},
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
)
async def update_dataset(
    service: Annotated[DatasetService, Depends(_get_service)],
    uid: uuid.UUID,
    data: DatasetUpdateRequest,
):
    dataset = await service.update_dataset(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("datasets.updated"),
        data = dataset,
    )


@router.post(
    "/{uid}/duplicate",
    response_model = ApiResponse[DatasetBaseResponse],
    status_code = status.HTTP_201_CREATED,
    summary = "Duplicate a dataset",
    description = (
        "Duplicates a dataset and its timeseries. The new dataset is always a `draft` and has no normalized output or input history. "
        "Params `includeTimeseries`, if true : every timeseries row is copied too. The copy is always a `draft`;"
        "use the validate endpoint to check it. Normalized output and input history are never copied."
    ),
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        }
    },
    dependencies = [Depends(require_permission(DATASET_CREATE))],
)
async def duplicate_dataset(
    service: Annotated[DatasetService, Depends(_get_service)],
    uid: uuid.UUID,
    data: DatasetDuplicateRequest | None = None,
):
    dataset = await service.duplicate_dataset(uid, data or DatasetDuplicateRequest())
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("datasets.duplicated"),
        data = dataset,
    )


@router.post(
    "/{uid}/validate",
    response_model = ApiResponse[DatasetValidateResponse],
    status_code = status.HTTP_200_OK,
    summary = "Validate a dataset (draft / invalid -> valid or queued)",
    description = (
        "Checks that every period in the dataset range has a valid row. Complete, automatic mode: the status becomes "
        "`on-queue-normalization` and the scheduler runs it on its next poll. Complete, manual mode: the status becomes "
        "`valid` and waits for the normalize endpoint. "
        "Incomplete: the status becomes `invalid` and the request fails with 422 and the counts. "
        "Any later timeseries write puts the dataset back in `draft`."
    ),
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Dataset not found"},
        status.HTTP_409_CONFLICT: {"model": ApiError, "description": "Dataset is queued for, running or finished normalization"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Missing or invalid periods; status set to invalid"},
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
)
async def validate_dataset(
    service: Annotated[DatasetTimeseriesService, Depends(_get_timeseries_service)],
    uid: uuid.UUID,
):
    dataset = await service.validate_dataset(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message(
            "datasets.validated_queued" if dataset.status == DatasetStatus.ON_QUEUE_NORMALIZATION else "datasets.validated"
        ),
        data = dataset,
    )


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    summary = "Delete a dataset",
    description = "Soft delete: the dataset gets `deleted_at` set and disappears from every read. Refused while it is queued for or running normalization, or while a project uses it.",
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Dataset not found"},
        status.HTTP_409_CONFLICT: {"model": ApiError, "description": "Dataset is queued for or running normalization, or is used by a project"},
    },
    dependencies = [Depends(require_permission(DATASET_DELETE))],
)
async def delete_dataset(
    service: Annotated[DatasetService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_dataset(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("datasets.deleted"),
        data = None,
    )


@router.patch(
    "/{uid}/upload-timeseries",
    response_model = ApiResponse[DatasetBaseResponse],
    status_code = status.HTTP_200_OK,
    summary = "Upload timeseries file (merge)",
    description = "Rows in the file are inserted or updated; existing rows not in the file are kept. The dataset goes back to `draft`.",
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Dataset is queued for, running or finished normalization"
        }
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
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
    response_model = ApiResponse[DatasetBaseResponse],
    status_code = status.HTTP_200_OK,
    summary = "Create or replace one timeseries row",
    description = "Upsert keyed by date (and periodIndex for biweekly): an existing row of that period is replaced. The dataset goes back to `draft`.",
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Dataset not found"
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Dataset is queued for, running or finished normalization"
        }
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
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
        "Outside the range : the row is removed. Either way the dataset goes back to `draft`; "
        "deleting a row that is already `missing` changes nothing."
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
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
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
            "description": "Dataset is in automatic mode (the scheduler normalizes it) or is not valid"
        }
    },
    dependencies = [Depends(require_permission(DATASET_EDIT))],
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
