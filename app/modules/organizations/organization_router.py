import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse
from app.dependencies.auth import get_session, require_superadmin
from app.modules.organizations.organization_service import OrganizationService
from app.modules.organizations.schemas import OrganizationFilter, OrganizationRequest, OrganizationResponse

# Organizations are managed by superadmins only
router = APIRouter(prefix = "/organizations", tags = ["Organizations"], dependencies = [Depends(require_superadmin)])


# Global operation across organizations, so the session is deliberately not organization-scoped
def _get_service(db: Annotated[AsyncSession, Depends(get_session)]) -> OrganizationService:
    return OrganizationService(db)


@router.get(
    "/",
    response_model = ApiResponse[list[OrganizationResponse]]
)
async def list_organizations(service: Annotated[OrganizationService, Depends(_get_service)], filters: Annotated[OrganizationFilter, Depends()]):
    organizations, meta = await service.list_organizations(filters)
    return ApiResponse(success = True, message = message("organizations.list_success"), data = organizations, meta = meta)


@router.get(
    "/{uid}",
    response_model = ApiResponse[OrganizationResponse],
    responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}}
)
async def get_organization(service: Annotated[OrganizationService, Depends(_get_service)], uid: uuid.UUID):
    return ApiResponse(success = True, message = message("general.success"), data = await service.show_organization(uid))


@router.post(
    "/",
    response_model = ApiResponse[OrganizationResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def create_organization(service: Annotated[OrganizationService, Depends(_get_service)], data: OrganizationRequest):
    organization = await service.create_organization(data)
    return ApiResponse(status = status.HTTP_201_CREATED, success = True, message = message("organizations.created"), data = organization)


@router.put(
    "/{uid}",
    response_model = ApiResponse[OrganizationResponse],
    responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}, status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def update_organization(service: Annotated[OrganizationService, Depends(_get_service)], uid: uuid.UUID, data: OrganizationRequest):
    return ApiResponse(success = True, message = message("organizations.updated"), data = await service.update_organization(uid, data))


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}, status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def delete_organization(service: Annotated[OrganizationService, Depends(_get_service)], uid: uuid.UUID):
    await service.delete_organization(uid)
    return ApiResponse(success = True, message = message("organizations.deleted"), data = None)
