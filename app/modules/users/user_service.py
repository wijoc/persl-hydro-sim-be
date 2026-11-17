import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.security import get_password_hash
from app.dependencies.auth import AuthContext
from app.models.role import Role
from app.models.user import User
from app.modules.auth.refresh_token_repository import RefreshTokenRepository
from app.modules.organizations.organization_repository import OrganizationRepository
from app.modules.roles.role_repository import RoleRepository
from app.modules.roles.role_service import active_organization, ensure_can_grant
from app.modules.users.schemas import (
    RoleSummary, UserCreateRequest, UserFilter, UserOrganizationAssignRequest, UserProfileUpdateRequest,
    UserResponse, UserRoleUpdateRequest,
)
from app.modules.users.user_repository import UserRepository
from app.shared.schemas import PaginationResponse


def _to_response(user: User, role: Role | None) -> UserResponse:
    response = UserResponse.model_validate(user)
    response.role = RoleSummary.model_validate(role) if role else None
    return response


def _conflict(fields: set[str]) -> HTTPException:
    text = message("users.already_taken")
    return HTTPException(
        status_code = status.HTTP_409_CONFLICT,
        detail = {"message": text, "errors": {field: [text] for field in sorted(fields)}},
    )


class UserService:
    def __init__(self, db: AsyncSession) -> None:
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)
        self.organizations = OrganizationRepository(db)

    # --- organization members (active organization; superadmin in "all organizations" sees every account)

    @staticmethod
    def _member_scope(auth: AuthContext) -> uuid.UUID | None:
        """Organization whose members are visible; None (every account) only for a superadmin."""
        return None if auth.is_superadmin and auth.organization_uid is None else active_organization(auth)

    async def list_users(self, auth: AuthContext, query: UserFilter) -> tuple[list[UserResponse], PaginationResponse]:
        filters = {"search": query.search.strip() if query.search else None, "limit": query.limit, "offset": query.offset}
        scope = self._member_scope(auth)
        rows = await self.users.select_members(scope, filters)
        total = await self.users.count_members(scope, filters)
        page_size = query.limit if query.limit > 0 else max(total, 1)
        meta = PaginationResponse(page = query.page, page_size = page_size, total_pages = max(math.ceil(total / page_size), 1), total_results = total)
        return [_to_response(user, role) for user, role in rows], meta

    async def show_user(self, auth: AuthContext, uid: uuid.UUID) -> UserResponse:
        user, role = await self._get_member(auth, uid)
        return _to_response(user, role)

    async def create_user(self, auth: AuthContext, data: UserCreateRequest) -> UserResponse:
        organization_uid = active_organization(auth)
        role = await self._assignable_role(auth, organization_uid, data.role_uid)

        taken = await self.users.select_taken_fields(data.username, data.email)
        if taken:
            raise _conflict(taken)

        user = await self.users.create(
            username = data.username,
            email = data.email.lower(),
            password = get_password_hash(data.password),
            full_name = data.full_name,
            last_organization_uid = organization_uid,
        )
        await self.users.add_membership(user.uid, organization_uid, role.uid)
        return _to_response(user, role)

    async def change_role(self, auth: AuthContext, uid: uuid.UUID, data: UserRoleUpdateRequest) -> UserResponse:
        organization_uid = active_organization(auth)
        user, current_role = await self._get_manageable_member(auth, uid)
        role = await self._assignable_role(auth, organization_uid, data.role_uid)

        membership = await self.users.get_membership(user.uid, organization_uid)
        await self.users.set_membership_role(membership, role.uid)
        return _to_response(user, role)

    async def remove_from_organization(self, auth: AuthContext, uid: uuid.UUID) -> None:
        organization_uid = active_organization(auth)
        user, _ = await self._get_manageable_member(auth, uid)
        await self.users.delete_membership(await self.users.get_membership(user.uid, organization_uid))

    # --- superadmin: accounts across organizations

    async def update_profile(self, auth: AuthContext, uid: uuid.UUID, data: UserProfileUpdateRequest) -> UserResponse:
        user = await self._get_account(uid)
        fields = data.model_dump(exclude_unset = True)
        if auth.user.uid == user.uid and fields.get("is_superadmin") is False:
            # Prevents the last superadmin from locking everyone out by accident
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("users.cannot_change_self"))

        taken = await self.users.select_taken_fields(fields.get("username"), fields.get("email"), exclude_uid = user.uid)
        if taken:
            raise _conflict(taken)
        if fields.get("email"):
            fields["email"] = fields["email"].lower()
        if fields.get("password"):
            fields["password"] = get_password_hash(fields["password"])
            # A reset password logs the account out everywhere
            await self.refresh_tokens.revoke_user(user.uid)
        # Required columns can't be cleared
        fields = {k: v for k, v in fields.items() if v is not None or k in ("full_name", "picture_id")}

        await self.users.update(user, **fields)
        member = await self.users.get_member(auth.organization_uid, uid) if auth.organization_uid else None
        return _to_response(user, member[1] if member else None)

    async def delete_account(self, auth: AuthContext, uid: uuid.UUID) -> None:
        user = await self._get_account(uid)
        if user.uid == auth.user.uid:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("users.cannot_change_self"))
        await self.users.soft_delete(user.uid)
        await self.refresh_tokens.revoke_user(user.uid)

    async def assign_organization(self, auth: AuthContext, uid: uuid.UUID, data: UserOrganizationAssignRequest) -> UserResponse:
        user = await self._get_account(uid)
        if not await self.organizations.get_by_uid(data.organization_uid):
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("organizations.not_found"))
        role = await self.roles.get_by_uid(data.role_uid, data.organization_uid)
        if not role:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("roles.not_found"))

        membership = await self.users.get_membership(user.uid, data.organization_uid)
        if membership:
            await self.users.set_membership_role(membership, role.uid)
        else:
            await self.users.add_membership(user.uid, data.organization_uid, role.uid)
        return _to_response(user, role)

    # --- guards

    async def _get_account(self, uid: uuid.UUID) -> User:
        user = await self.users.get_by_uid(uid)
        if not user:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("users.not_found"))
        return user

    async def _get_member(self, auth: AuthContext, uid: uuid.UUID) -> tuple[User, Role | None]:
        member = await self.users.get_member(self._member_scope(auth), uid)
        if not member:
            # Users of other organizations are reported as missing
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("users.not_found"))
        return member

    async def _get_manageable_member(self, auth: AuthContext, uid: uuid.UUID) -> tuple[User, Role]:
        """A member whose role / membership the current user may change."""
        user, role = await self._get_member(auth, uid)
        if user.uid == auth.user.uid:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("users.cannot_change_self"))
        if not auth.is_superadmin:
            if user.is_superadmin:
                raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("general.forbidden"))
            # Members holding permissions the current user lacks are out of reach (no demoting a more privileged member)
            ensure_can_grant(auth, await self.roles.select_permissions_by_role(role.uid))
        return user, role

    async def _assignable_role(self, auth: AuthContext, organization_uid: uuid.UUID, role_uid: uuid.UUID) -> Role:
        role = await self.roles.get_by_uid(role_uid, organization_uid)
        if not role:
            raise HTTPException(
                status_code = status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail = {"message": message("roles.not_found"), "errors": {"roleUid": [message("roles.not_found")]}},
            )
        # Assigning a role hands out its permissions
        ensure_can_grant(auth, await self.roles.select_permissions_by_role(role.uid))
        return role
