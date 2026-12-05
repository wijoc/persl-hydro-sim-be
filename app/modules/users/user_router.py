import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.permissions import USER_CREATE, USER_DELETE, USER_EDIT, USER_READ
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse
from app.dependencies.auth import AuthContext, require_permission, require_superadmin
from app.dependencies.database import get_db
from app.modules.users.schemas import (
    UserCreateRequest, UserFilter, UserOrganizationAssignRequest, UserProfileUpdateRequest, UserResponse, UserRoleUpdateRequest,
)
from app.modules.users.user_service import UserService

router = APIRouter(prefix = "/users", tags = ["Users"])


# Superadmin only: act on another organization than the active one
OrganizationScope = Annotated[uuid.UUID | None, Query(alias = "organizationUid")]


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> UserService:
    return UserService(db)


# Organization's member ornly
@router.get("/", response_model = ApiResponse[list[UserResponse]])
async def list_users(
    auth: Annotated[AuthContext, Depends(require_permission(USER_READ))],
    service: Annotated[UserService, Depends(_get_service)],
    query_params: Annotated[UserFilter, Depends()],
):
    users, meta = await service.list_users(auth, query_params)
    return ApiResponse(success = True, message = message("users.list_success"), data = users, meta = meta)


@router.get("/{uid}", response_model = ApiResponse[UserResponse], responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}})
async def get_user(
    auth: Annotated[AuthContext, Depends(require_permission(USER_READ))],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
):
    return ApiResponse(success = True, message = message("general.success"), data = await service.show_user(auth, uid))


@router.post(
    "/",
    response_model = ApiResponse[UserResponse],
    status_code = status.HTTP_201_CREATED,
    responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}, status.HTTP_409_CONFLICT: {"model": ApiError}},
)
async def create_user(
    auth: Annotated[AuthContext, Depends(require_permission(USER_CREATE))],
    service: Annotated[UserService, Depends(_get_service)],
    background_tasks: BackgroundTasks,
    data: UserCreateRequest,
    organization_uid: OrganizationScope = None,
):
    user = await service.create_user(auth, data, background_tasks, organization_uid)
    return ApiResponse(status = status.HTTP_201_CREATED, success = True, message = message("users.created"), data = user)


@router.patch("/{uid}/role", response_model = ApiResponse[UserResponse], responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}})
async def change_user_role(
    auth: Annotated[AuthContext, Depends(require_permission(USER_EDIT))],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
    data: UserRoleUpdateRequest,
    organization_uid: OrganizationScope = None,
):
    return ApiResponse(success = True, message = message("users.updated"), data = await service.change_role(auth, uid, data, organization_uid))


@router.delete("/{uid}/membership", response_model = ApiResponse[None], responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError}})
async def remove_user_from_organization(
    auth: Annotated[AuthContext, Depends(require_permission(USER_DELETE))],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
    organization_uid: OrganizationScope = None,
):
    await service.remove_from_organization(auth, uid, organization_uid)
    return ApiResponse(success = True, message = message("users.removed"), data = None)


# Superadmin only routes
@router.patch("/{uid}", response_model = ApiResponse[UserResponse], responses = {status.HTTP_409_CONFLICT: {"model": ApiError}})
async def update_user_profile(
    auth: Annotated[AuthContext, Depends(require_superadmin)],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
    data: UserProfileUpdateRequest,
):
    return ApiResponse(success = True, message = message("users.updated"), data = await service.update_profile(auth, uid, data))


@router.delete("/{uid}", response_model = ApiResponse[None], responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}})
async def delete_user_account(
    auth: Annotated[AuthContext, Depends(require_superadmin)],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_account(auth, uid)
    return ApiResponse(success = True, message = message("users.deleted"), data = None)


@router.post("/{uid}/organizations", response_model = ApiResponse[UserResponse], responses = {status.HTTP_404_NOT_FOUND: {"model": ApiNotFound}})
async def assign_user_organization(
    auth: Annotated[AuthContext, Depends(require_superadmin)],
    service: Annotated[UserService, Depends(_get_service)],
    uid: uuid.UUID,
    data: UserOrganizationAssignRequest,
):
    return ApiResponse(success = True, message = message("users.assigned"), data = await service.assign_organization(auth, uid, data))
