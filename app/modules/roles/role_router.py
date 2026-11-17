import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.permissions import ROLE_CREATE, ROLE_DELETE, ROLE_EDIT, ROLE_READ
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse
from app.dependencies.auth import AuthContext, require_permission
from app.dependencies.database import get_db
from app.modules.roles.role_service import RoleService
from app.modules.roles.schemas import PermissionResponse, RoleCreateRequest, RoleResponse, RoleUpdateRequest

router = APIRouter(tags = ["Roles"])


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> RoleService:
    return RoleService(db)


@router.get(
    "/permissions",
    response_model = ApiResponse[list[PermissionResponse]]
)
async def list_permissions(
    _: Annotated[AuthContext, Depends(require_permission(ROLE_READ))],
    service: Annotated[RoleService, Depends(_get_service)],
):
    return ApiResponse(success = True, message = message("general.success"), data = await service.list_permissions())


@router.get(
    "/roles",
    response_model = ApiResponse[list[RoleResponse]]
)
async def list_roles(
    auth: Annotated[AuthContext, Depends(require_permission(ROLE_READ))],
    service: Annotated[RoleService, Depends(_get_service)],
):
    return ApiResponse(success = True, message = message("roles.list_success"), data = await service.list_roles(auth))


@router.get(
    "/roles/{uid}",
    response_model = ApiResponse[RoleResponse],
    responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}}
)
async def get_role(
    auth: Annotated[AuthContext, Depends(require_permission(ROLE_READ))],
    service: Annotated[RoleService, Depends(_get_service)],
    uid: uuid.UUID,
):
    return ApiResponse(success = True, message = message("general.success"), data = await service.show_role(auth, uid))


@router.post(
    "/roles",
    response_model = ApiResponse[RoleResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}, status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def create_role(
    auth: Annotated[AuthContext, Depends(require_permission(ROLE_CREATE))],
    service: Annotated[RoleService, Depends(_get_service)],
    data: RoleCreateRequest,
):
    role = await service.create_role(auth, data)
    return ApiResponse(status = status.HTTP_201_CREATED, success = True, message = message("roles.created"), data = role)


@router.put(
    "/roles/{uid}",
    response_model = ApiResponse[RoleResponse],
    responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}, status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}},
)
async def update_role(
    auth: Annotated[AuthContext, Depends(require_permission(ROLE_EDIT))],
    service: Annotated[RoleService, Depends(_get_service)],
    uid: uuid.UUID,
    data: RoleUpdateRequest,
):
    return ApiResponse(success = True, message = message("roles.updated"), data = await service.update_role(auth, uid, data))


@router.delete(
    "/roles/{uid}",
    response_model = ApiResponse[None],
    responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}, status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def delete_role(
    auth: Annotated[AuthContext, Depends(require_permission(ROLE_DELETE))],
    service: Annotated[RoleService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_role(auth, uid)
    return ApiResponse(success = True, message = message("roles.deleted"), data = None)
