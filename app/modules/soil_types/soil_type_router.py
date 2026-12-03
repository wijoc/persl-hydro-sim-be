import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request
from app.dependencies.auth import require_auth, require_permission
from app.core.permissions import MASTER_DATA_EDIT
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.soil_types.schemas.soil_type_response import SoilTypeResponse, SoilTypeOptionResponse
from app.modules.soil_types.schemas import *

from app.modules.soil_types.soil_type_repository import SoilTypeRepository
from app.modules.soil_types.soil_type_service import SoilTypeService

router = APIRouter(prefix = "/soil-types", tags=["Soil Types"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> SoilTypeService:
    return SoilTypeService(repository = SoilTypeRepository(db))


@router.get("/", response_model = ApiResponse[list[SoilTypeResponse] | list[SoilTypeOptionResponse]], dependencies = [Depends(require_auth)])
async def list_soil_types(
    request: Request,
    service: Annotated[SoilTypeService, Depends(_get_service)],
    filters: Annotated[SoilTypeFilter, Depends()]
):
    soil_types, meta = await service.get_all_soil_types(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("soil_types.list_success"),
        data = soil_types,
        meta = meta
    )


@router.post(
    "/",
    response_model = ApiResponse[SoilTypeResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def create_soil_type(
    service: Annotated[SoilTypeService, Depends(_get_service)],
    data: SoilTypeCreateRequest,
):
    soil_type = await service.create_soil_type(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("soil_types.created"),
        data = soil_type,
    )


@router.put(
    "/{uid}",
    response_model = ApiResponse[SoilTypeResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — one or more fields failed validation.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Soil type not found",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def update_soil_type(
    service: Annotated[SoilTypeService, Depends(_get_service)],
    uid: uuid.UUID,
    data: SoilTypeUpdateRequest,
):
    soil_type = await service.update_soil_type(uid, data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("soil_types.updated"),
        data = soil_type,
    )


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Soil type not found",
        },
        status.HTTP_409_CONFLICT: {
            "model": ApiError,
            "description": "Soil type is still used by a basin",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def delete_soil_type(
    service: Annotated[SoilTypeService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_soil_type(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("soil_types.deleted"),
        data = None,
    )
