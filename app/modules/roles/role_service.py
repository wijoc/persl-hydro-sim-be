import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.dependencies.auth import AuthContext
from app.models.permission import Permission
from app.models.role import Role
from app.modules.roles.role_repository import RoleRepository
from app.modules.roles.schemas import PermissionResponse, RoleCreateRequest, RoleFilter, RoleResponse, RoleUpdateRequest
from app.shared.schemas import PaginationResponse


def active_organization(auth: AuthContext, organization_uid: uuid.UUID | None = None) -> uuid.UUID:
    """
    Organization that organization-level management acts on: the active one, or `organization_uid`.
    Only a superadmin may target an organization other than the active one.
    """
    if organization_uid is not None and organization_uid != auth.organization_uid:
        if not auth.is_superadmin:
            raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("general.forbidden"))
        return organization_uid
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

    async def list_roles(self, auth: AuthContext, query_params: RoleFilter) -> tuple[list[RoleResponse], PaginationResponse]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"name", "is_system", "created_at"}
        allowed_order = {"asc", "desc"}

        # Sanitize 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "name"
        order = query_params.order.lower() if query_params.order.lower() in allowed_order else "asc"

        # Construct a sanitized dictionary to decouple router schemas from repository
        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            # Sanitize 'search' (trim whitespace and skip if empty string)
            "search": query_params.search.strip() or None if query_params.search else None,
        }

        organization_uid = active_organization(auth, query_params.organization_uid)
        roles = await self.repository.select_by_filter(organization_uid, safe_filters)
        total = await self.repository.count_by_filter(organization_uid, safe_filters)
        page_size = query_params.limit if query_params.limit > 0 else max(total, 1)
        meta = PaginationResponse(page = query_params.page, page_size = page_size, total_pages = max(math.ceil(total / page_size), 1), total_results = total)
        return [await self._to_response(role) for role in roles], meta

    async def show_role(self, auth: AuthContext, uid: uuid.UUID, organization_uid: uuid.UUID | None = None) -> RoleResponse:
        return await self._to_response(await self.get_role(auth, uid, organization_uid))

    async def get_role(self, auth: AuthContext, uid: uuid.UUID, organization_uid: uuid.UUID | None = None) -> Role:
        role = await self.repository.get_by_uid(uid, active_organization(auth, organization_uid))
        if not role:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("roles.not_found"))
        return role

    async def create_role(self, auth: AuthContext, data: RoleCreateRequest, organization_uid: uuid.UUID | None = None) -> RoleResponse:
        organization_uid = active_organization(auth, organization_uid)
        name = data.name.strip()
        await self._ensure_unique_name(organization_uid, name)

        permissions = await self._load_permissions(data.permission_uids)
        ensure_can_grant(auth, permissions)

        role = await self.repository.create(organization_uid, name, data.description, [p.uid for p in permissions])
        return await self._to_response(role)

    async def update_role(
        self, auth: AuthContext, uid: uuid.UUID, data: RoleUpdateRequest, organization_uid: uuid.UUID | None = None,
    ) -> RoleResponse:
        role = await self.get_role(auth, uid, organization_uid)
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

    async def delete_role(self, auth: AuthContext, uid: uuid.UUID, organization_uid: uuid.UUID | None = None) -> None:
        role = await self.get_role(auth, uid, organization_uid)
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
