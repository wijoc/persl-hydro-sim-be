import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request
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


@router.get("/", response_model = ApiResponse[list[SoilTypeResponse] | list[SoilTypeOptionResponse]])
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
