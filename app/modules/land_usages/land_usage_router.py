import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status, Request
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


@router.get("/", response_model = ApiResponse[list[LandUsageResponse] | list[LandUsageOptionResponse]])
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
