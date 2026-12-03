import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request
from app.dependencies.auth import require_auth, require_permission
from app.core.permissions import MASTER_DATA_EDIT
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.land_usages.schemas.land_usage_response import LandUsageResponse, LandUsageOptionResponse
from app.modules.land_usages.schemas import *

from app.modules.land_usages.land_usage_repository import LandUsageRepository
from app.modules.land_usages.land_usage_service import LandUsageService

router = APIRouter(prefix = "/land-usages", tags=["Land Usages"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> LandUsageService:
    return LandUsageService(repository = LandUsageRepository(db))


@router.get("/", response_model = ApiResponse[list[LandUsageResponse] | list[LandUsageOptionResponse]], dependencies = [Depends(require_auth)])
async def list_land_usages(
    request: Request,
    service: Annotated[LandUsageService, Depends(_get_service)],
    filters: Annotated[LandUsageFilter, Depends()]
):
    land_usages, meta = await service.get_all_land_usages(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("land_usages.list_success"),
        data = land_usages,
        meta = meta
    )


@router.post(
    "/",
    response_model = ApiResponse[LandUsageResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def create_land_usage(
    service: Annotated[LandUsageService, Depends(_get_service)],
    data: LandUsageCreateRequest,
):
    land_usage = await service.create_land_usage(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("land_usages.created"),
        data = land_usage,
    )


@router.put(
    "/{uid}",
    response_model = ApiResponse[LandUsageResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Land usage not found",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def update_land_usage(
    service: Annotated[LandUsageService, Depends(_get_service)],
    uid: uuid.UUID,
    data: LandUsageUpdateRequest,
):
    land_usage = await service.update_land_usage(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("land_usages.updated"),
        data = land_usage,
    )


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Land usage not found",
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Land usage is still used by a basin",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def delete_land_usage(
    service: Annotated[LandUsageService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_land_usage(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("land_usages.deleted"),
        data = None,
    )
