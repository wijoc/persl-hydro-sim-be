import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.dependencies.auth import AuthContext
from app.models.permission import Permission
from app.models.role import Role
from app.modules.roles.role_repository import RoleRepository
from app.modules.roles.schemas import PermissionResponse, RoleCreateRequest, RoleResponse, RoleUpdateRequest


def active_organization(auth: AuthContext) -> uuid.UUID:
    """Organization-level management needs an active organization (a superadmin must switch into one first)."""
    if auth.organization_uid is None:
        raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("auth.organization_required"))
    return auth.organization_uid


def ensure_can_grant(auth: AuthContext, permissions: list[Permission]) -> None:
    """
    Privilege-escalation guard: a user can only hand out (or take away) permissions they hold themselves,
    and permissions marked only_superadmin_grant are reserved to superadmins.
    """
    if auth.is_superadmin:
        return
    if any(p.only_superadmin_grant or p.name not in auth.permissions for p in permissions):
        raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("roles.cannot_grant"))


class RoleService:
    def __init__(self, db: AsyncSession) -> None:
        self.repository = RoleRepository(db)

    async def list_permissions(self) -> list[PermissionResponse]:
        return [PermissionResponse.model_validate(p) for p in await self.repository.select_permissions()]

    async def list_roles(self, auth: AuthContext) -> list[RoleResponse]:
        roles = await self.repository.select_by_organization(active_organization(auth))
        return [await self._to_response(role) for role in roles]

    async def show_role(self, auth: AuthContext, uid: uuid.UUID) -> RoleResponse:
        return await self._to_response(await self.get_role(auth, uid))

    async def get_role(self, auth: AuthContext, uid: uuid.UUID) -> Role:
        role = await self.repository.get_by_uid(uid, active_organization(auth))
        if not role:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("roles.not_found"))
        return role

    async def create_role(self, auth: AuthContext, data: RoleCreateRequest) -> RoleResponse:
        organization_uid = active_organization(auth)
        name = data.name.strip()
        await self._ensure_unique_name(organization_uid, name)

        permissions = await self._load_permissions(data.permission_uids)
        ensure_can_grant(auth, permissions)

        role = await self.repository.create(organization_uid, name, data.description, [p.uid for p in permissions])
        return await self._to_response(role)

    async def update_role(self, auth: AuthContext, uid: uuid.UUID, data: RoleUpdateRequest) -> RoleResponse:
        role = await self.get_role(auth, uid)
        name = data.name.strip()
        if role.is_system and name != role.name:
            # Fixed roles are found by name (default roles of an organization)
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("roles.system_rename"))
        await self._ensure_unique_name(role.organization_uid, name, exclude_uid = role.uid)

        current = {p.uid: p for p in await self.repository.select_permissions_by_role(role.uid)}
        wanted = {p.uid: p for p in await self._load_permissions(data.permission_uids)}
        changed = [p for uid_, p in (current | wanted).items() if (uid_ in current) != (uid_ in wanted)]
        ensure_can_grant(auth, changed)

        await self.repository.update(role, name, data.description)
        await self.repository.set_permissions(role.uid, list(wanted))
        return await self._to_response(role)

    async def delete_role(self, auth: AuthContext, uid: uuid.UUID) -> None:
        role = await self.get_role(auth, uid)
        if role.is_system and not auth.is_superadmin:
            raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("roles.system_delete"))
        if await self.repository.count_members(role.uid):
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("roles.in_use"))
        await self.repository.delete(role)

    async def _load_permissions(self, permission_uids: list[uuid.UUID]) -> list[Permission]:
        permissions = await self.repository.select_permissions_by_uids(list(dict.fromkeys(permission_uids)))
        if len(permissions) != len(set(permission_uids)):
            raise HTTPException(
                status_code = status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail = {"message": message("roles.unknown_permission"), "errors": {"permissionUids": [message("roles.unknown_permission")]}},
            )
        return permissions

    async def _ensure_unique_name(self, organization_uid: uuid.UUID, name: str, exclude_uid: uuid.UUID | None = None) -> None:
        if await self.repository.name_exists(organization_uid, name, exclude_uid):
            raise HTTPException(
                status_code = status.HTTP_409_CONFLICT,
                detail = {"message": message("roles.name_taken"), "errors": {"name": [message("roles.name_taken")]}},
            )

    async def _to_response(self, role: Role) -> RoleResponse:
        return RoleResponse(
            uid = role.uid,
            name = role.name,
            description = role.description,
            is_system = role.is_system,
            permissions = [PermissionResponse.model_validate(p) for p in await self.repository.select_permissions_by_role(role.uid)],
            member_count = await self.repository.count_members(role.uid),
        )
