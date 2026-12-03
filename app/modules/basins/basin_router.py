import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request
from app.dependencies.auth import require_permission
from app.core.permissions import BASIN_CREATE, BASIN_DELETE, BASIN_EDIT, BASIN_READ
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

# from app.modules.basins.schemas.basin_requests import BasinFilter
# from app.modules.basins.schemas.basin_responses import BasinListResponse
# from app.modules.basins.schemas.basin_create import BasinCreateRequest
# from app.modules.basins.schemas.basin_update import BasinUpdateRequest
from app.modules.basins.schemas.basin_responses import BasinResponse, BasinOptionResponse, BasinOptionMapResponse
from app.modules.basins.schemas import *

from app.modules.basins.basin_repository import BasinRepository
from app.modules.basins.basin_service import BasinService

router = APIRouter(prefix = "/basins", tags=["Basins"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> BasinService:
    return BasinService(repository = BasinRepository(db))


@router.get("/", response_model = ApiResponse[list[BasinResponse] | list[BasinOptionMapResponse] | list[BasinOptionResponse]], dependencies = [Depends(require_permission(BASIN_READ))])
async def list_basins(
    request: Request,
    service: Annotated[BasinService, Depends(_get_service)],
    filters: Annotated[BasinFilter, Depends()]
):
    # Manually extract status to support multiple query params, and handle both :
    # status=a&status=b, or
    # status[]=a&status[]=b
    statuses = request.query_params.getlist("status") + request.query_params.getlist("status[]")
    if statuses:
        filters.status = ",".join(statuses)

    basins, meta = await service.get_all_basins(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("basins.list_success"),
        data = basins,
        meta = meta
    )


# Must stay above "/{uid}" so "summary" isn't parsed as a uid
@router.get(
    "/summary",
    response_model = ApiResponse[BasinSummaryResponse],
    status_code = status.HTTP_200_OK,
    dependencies = [Depends(require_permission(BASIN_READ))],
)
async def get_basin_summary(
    service: Annotated[BasinService, Depends(_get_service)],
):
    summary = await service.get_basin_summary()
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("basins.summary_success"),
        data = summary
    )


@router.get(
    "/{uid}",
    response_model = ApiResponse[BasinDetailResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Basin not found",
        }
    },
    dependencies = [Depends(require_permission(BASIN_READ))],
)
async def get_basin_detail(
    service: Annotated[BasinService, Depends(_get_service)],
    uid: uuid.UUID
):
    basin = await service.show_basin(uid)
    return ApiResponse(
        status = 200,
        success = True,
        message = message("basins.detail_success"),
        data = basin
    )


@router.post(
    "/",

    # For documentation and format when send response
    response_model = ApiResponse[BasinCreateResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        }
    },
    dependencies = [Depends(require_permission(BASIN_CREATE))],
)
async def create_basin(
    service: Annotated[BasinService, Depends(_get_service)],
    data: BasinCreateRequest,
):
    basin = await service.create_basin(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("basins.create_success"),
        data = basin,
    )


@router.put(
    "/{uid}",
    response_model = ApiResponse[BasinUpdateResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Basin not found",
        }
    },
    dependencies = [Depends(require_permission(BASIN_EDIT))],
)
async def update_basin(
    service: Annotated[BasinService, Depends(_get_service)],
    uid: uuid.UUID,
    data: BasinUpdateRequest,
):
    basin = await service.update_basin(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("basins.updated"),
        data = basin,
    )


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Basin not found",
        }
    },
    dependencies = [Depends(require_permission(BASIN_DELETE))],
)
async def delete_basin(
    service: Annotated[BasinService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_basin(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("basins.deleted"),
        data = None,
    )
