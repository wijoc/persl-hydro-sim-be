from typing import Annotated

from fastapi import APIRouter, Depends, status
from app.dependencies.auth import require_auth, require_permission
from app.core.permissions import MASTER_DATA_EDIT
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse

from app.modules.settings.schemas import SettingFilter, SettingBatchUpdateRequest, SettingResponse

from app.modules.settings.setting_repository import SettingRepository
from app.modules.settings.setting_service import SettingService

router = APIRouter(prefix = "/settings", tags=["Settings"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> SettingService:
    return SettingService(repository = SettingRepository(db))


@router.get("/", response_model = ApiResponse[list[SettingResponse]], dependencies = [Depends(require_auth)])
async def list_settings(
    service: Annotated[SettingService, Depends(_get_service)],
    filters: Annotated[SettingFilter, Depends()]
):
    settings, meta = await service.get_all_settings(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("settings.list_success"),
        data = settings,
        meta = meta
    )


@router.get(
    "/{key}",
    response_model = ApiResponse[SettingResponse],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_404_NOT_FOUND: {
            "model": ApiNotFound,
            "description": "Setting not found",
        }
    },
    dependencies = [Depends(require_auth)],
)
async def get_setting_detail(
    service: Annotated[SettingService, Depends(_get_service)],
    key: str
):
    setting = await service.show_setting(key)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("settings.detail_success"),
        data = setting
    )


@router.put(
    "/",
    response_model = ApiResponse[list[SettingResponse]],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — unknown / duplicate key, key outside group, or value out of range. Nothing is saved.",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def update_settings(
    service: Annotated[SettingService, Depends(_get_service)],
    data: SettingBatchUpdateRequest,
):
    # Batch upsert, all or nothing : e.g. 1 request per group / form, the only endpoint to write settings
    settings = await service.update_settings(data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("settings.updated"),
        data = settings,
    )
