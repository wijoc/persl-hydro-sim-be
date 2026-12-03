from typing import Annotated

from fastapi import APIRouter, Depends, status
from app.dependencies.auth import require_auth, require_permission
from app.core.permissions import MASTER_DATA_EDIT
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiResponse

from app.modules.settings.schemas import InfiltrationCoefficientSyncRequest, InfiltrationCoefficientResponse

from app.modules.settings.infiltration_coefficient_repository import InfiltrationCoefficientRepository
from app.modules.settings.infiltration_coefficient_service import InfiltrationCoefficientService

# Must be included before setting_router so the static path is not captured by "/settings/{key}"
router = APIRouter(prefix = "/settings/infiltration-coefficients", tags=["Settings"])

def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> InfiltrationCoefficientService:
    return InfiltrationCoefficientService(repository = InfiltrationCoefficientRepository(db))


@router.get("", response_model = ApiResponse[list[InfiltrationCoefficientResponse]], dependencies = [Depends(require_auth)])
async def list_infiltration_coefficients(
    service: Annotated[InfiltrationCoefficientService, Depends(_get_service)],
):
    coefficients = await service.get_all_infiltration_coefficients()
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("settings.infiltration_coefficients.list_success"),
        data = coefficients,
    )


@router.put(
    "",
    response_model = ApiResponse[list[InfiltrationCoefficientResponse]],
    status_code = status.HTTP_200_OK,
    responses = {
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ApiError,
            "description": "Validation error — unknown soil type / land usage, duplicate pair, or coefficient out of range. Nothing is saved.",
        }
    },
    dependencies = [Depends(require_permission(MASTER_DATA_EDIT))],
)
async def sync_infiltration_coefficients(
    service: Annotated[InfiltrationCoefficientService, Depends(_get_service)],
    data: InfiltrationCoefficientSyncRequest,
):
    # Full matrix sync, all or nothing : pair missing from the input is permanently deleted
    coefficients = await service.sync_infiltration_coefficients(data)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("settings.infiltration_coefficients.updated"),
        data = coefficients,
    )
