from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiResponse
from app.dependencies.auth import CurrentAuth, get_session
from app.modules.auth.auth_service import AuthService
from app.modules.auth.schemas import (
    ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, RefreshRequest, ResetPasswordRequest, SessionResponse,
    SwitchOrganizationRequest, TokenResponse, UpdateMeRequest,
)

router = APIRouter(prefix = "/auth", tags = ["Auth"])


def _get_service(db: Annotated[AsyncSession, Depends(get_session)]) -> AuthService:
    return AuthService(db)


@router.post(
    "/login",
    response_model = ApiResponse[TokenResponse],
    responses = {status.HTTP_401_UNAUTHORIZED: {"model": ApiError, "description": "Wrong login or password"}},
)
async def login(service: Annotated[AuthService, Depends(_get_service)], data: LoginRequest):
    return ApiResponse(success = True, message = message("auth.login_success"), data = await service.login(data))


@router.post(
    "/refresh",
    response_model = ApiResponse[TokenResponse],
    responses = {status.HTTP_401_UNAUTHORIZED: {"model": ApiError, "description": "Refresh token invalid, expired or reused: log in again"}},
)
async def refresh(service: Annotated[AuthService, Depends(_get_service)], data: RefreshRequest):
    # No access token needed: this is how an expired one (code 4013) is replaced
    return ApiResponse(success = True, message = message("auth.refresh_success"), data = await service.refresh(data))


@router.post(
    "/logout",
    response_model = ApiResponse[None],
    responses = {status.HTTP_401_UNAUTHORIZED: {"model": ApiError, "description": "Refresh token invalid"}},
)
async def logout(service: Annotated[AuthService, Depends(_get_service)], data: RefreshRequest):
    await service.logout(data)
    return ApiResponse(success = True, message = message("auth.logout_success"), data = None)


@router.post(
    "/switch-organization",
    response_model = ApiResponse[TokenResponse],
    responses = {status.HTTP_403_FORBIDDEN: {"model": ApiError, "description": "Not a member of the organization"}},
)
async def switch_organization(auth: CurrentAuth, service: Annotated[AuthService, Depends(_get_service)], data: SwitchOrganizationRequest):
    # Returns a new pair in the same session; the previous access token stays valid until it expires
    return ApiResponse(success = True, message = message("auth.switch_success"), data = await service.switch_organization(auth, data))


@router.get(
    "/me",
    response_model = ApiResponse[SessionResponse]
)
async def get_me(auth: CurrentAuth, service: Annotated[AuthService, Depends(_get_service)]):
    return ApiResponse(success = True, message = message("general.success"), data = await service.session(auth))


@router.patch(
    "/me",
    response_model = ApiResponse[SessionResponse]
)
async def update_me(auth: CurrentAuth, service: Annotated[AuthService, Depends(_get_service)], data: UpdateMeRequest):
    return ApiResponse(success = True, message = message("auth.profile_updated"), data = await service.update_me(auth, data))


@router.put(
    "/me/picture",
    response_model = ApiResponse[SessionResponse],
    summary = "Upload own profile picture",
    description = (
        "multipart/form-data with one file field `picture`: JPEG, PNG or WebP, at most 5 MB. "
        "Stored center-cropped to 512x512 WebP, without its metadata. Replaces the previous picture; "
        "`user.pictureUrl` (relative to the API host) changes on every upload."
    ),
    responses = {status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Missing file, too large, or not a JPEG / PNG / WebP image"}},
)
async def update_picture(
    auth: CurrentAuth,
    service: Annotated[AuthService, Depends(_get_service)],
    picture: Annotated[UploadFile, File()],
):
    return ApiResponse(success = True, message = message("auth.picture_updated"), data = await service.update_picture(auth, picture))


@router.delete(
    "/me/picture",
    response_model = ApiResponse[SessionResponse],
    summary = "Remove own profile picture",
)
async def delete_picture(auth: CurrentAuth, service: Annotated[AuthService, Depends(_get_service)]):
    return ApiResponse(success = True, message = message("auth.picture_removed"), data = await service.delete_picture(auth))


@router.post(
    "/change-password",
    response_model = ApiResponse[None],
    responses = {status.HTTP_400_BAD_REQUEST: {"model": ApiError, "description": "Current password is wrong"}},
)
async def change_password(auth: CurrentAuth, service: Annotated[AuthService, Depends(_get_service)], data: ChangePasswordRequest):
    await service.change_password(auth, data)

    return ApiResponse(success = True, message = message("auth.password_changed"), data = None)


@router.post("/forgot-password", response_model = ApiResponse[None])
async def forgot_password(
    service: Annotated[AuthService, Depends(_get_service)],
    background_tasks: BackgroundTasks,
    data: ForgotPasswordRequest,
):
    await service.forgot_password(data, background_tasks)

    return ApiResponse(success = True, message = message("auth.password_reset_requested"), data = None)


@router.post(
    "/reset-password",
    response_model = ApiResponse[None],
    responses = {status.HTTP_400_BAD_REQUEST: {"model": ApiError, "description": "Link invalid, expired or already used"}},
)
async def reset_password(service: Annotated[AuthService, Depends(_get_service)], data: ResetPasswordRequest):
    await service.reset_password(data)

    return ApiResponse(success = True, message = message("auth.password_reset_success"), data = None)
