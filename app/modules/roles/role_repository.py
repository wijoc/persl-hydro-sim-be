import uuid

from sqlalchemy import select, func, delete, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import DEFAULT_ROLE_PERMISSIONS, DEFAULT_ROLE_DESCRIPTIONS
from app.models.permission import Permission
from app.models.role import Role
from app.models.role_permission_relation import RolePermissionRelation
from app.models.user_organization_relation import UserOrganizationRelation


class RoleRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # --- permissions

    async def select_permissions(self) -> list[Permission]:
        return list((await self.db.execute(select(Permission).order_by(Permission.name.asc()))).scalars().all())

    async def select_permissions_by_uids(self, permission_uids: list[uuid.UUID]) -> list[Permission]:
        if not permission_uids:
            return []
        stmt = select(Permission).where(Permission.uid.in_(permission_uids))
        return list((await self.db.execute(stmt)).scalars().all())

    async def select_permissions_by_role(self, role_uid: uuid.UUID) -> list[Permission]:
        stmt = (
            select(Permission)
            .join(RolePermissionRelation, RolePermissionRelation.permission_uid == Permission.uid)
            .where(RolePermissionRelation.role_uid == role_uid)
            .order_by(Permission.name.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def select_permission_names(self, role_uid: uuid.UUID) -> list[str]:
        return [p.name for p in await self.select_permissions_by_role(role_uid)]

    # --- roles

    async def get_by_uid(self, role_uid: uuid.UUID, organization_uid: uuid.UUID) -> Role | None:
        stmt = select(Role).where(Role.uid == role_uid, Role.organization_uid == organization_uid)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def select_by_filter(self, organization_uid: uuid.UUID, filters: dict) -> list[Role]:
        stmt = self._filtered(select(Role), organization_uid, filters)
        # Dynamic sorting ('order_by' is whitelisted by the service)
        order_column = getattr(Role, filters.get("order_by", "name"), Role.name)
        if filters.get("order", "asc") == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Role.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Role.uid))
        if filters.get("limit", -1) != -1:
            stmt = stmt.offset(filters["offset"]).limit(filters["limit"])
        return list((await self.db.execute(stmt)).scalars().all())

    async def count_by_filter(self, organization_uid: uuid.UUID, filters: dict) -> int:
        return (await self.db.execute(self._filtered(select(func.count(Role.id)), organization_uid, filters))).scalar_one()

    @staticmethod
    def _filtered(stmt, organization_uid: uuid.UUID, filters: dict):
        stmt = stmt.where(Role.organization_uid == organization_uid)
        if filters.get("search"):
            stmt = stmt.where(Role.name.ilike(f"%{filters['search']}%"))
        return stmt

    async def name_exists(self, organization_uid: uuid.UUID, name: str, exclude_uid: uuid.UUID | None = None) -> bool:
        stmt = select(Role.uid).where(Role.organization_uid == organization_uid, func.lower(Role.name) == name.lower())
        if exclude_uid:
            stmt = stmt.where(Role.uid != exclude_uid)
        return (await self.db.execute(stmt.limit(1))).first() is not None

    async def count_members(self, role_uid: uuid.UUID) -> int:
        stmt = select(func.count(UserOrganizationRelation.id)).where(UserOrganizationRelation.role_uid == role_uid)
        return (await self.db.execute(stmt)).scalar_one()

    async def create(
        self, organization_uid: uuid.UUID, name: str, description: str | None,
        permission_uids: list[uuid.UUID], is_system: bool = False,
    ) -> Role:
        role = Role(uid = uuid.uuid7(), organization_uid = organization_uid, name = name, description = description, is_system = is_system)
        self.db.add(role)
        await self.db.flush()
        await self.set_permissions(role.uid, permission_uids)
        await self.db.refresh(role)
        return role

    async def update(self, role: Role, name: str, description: str | None) -> Role:
        role.name = name
        role.description = description
        await self.db.flush()
        await self.db.refresh(role)
        return role

    async def set_permissions(self, role_uid: uuid.UUID, permission_uids: list[uuid.UUID]) -> None:
        await self.db.execute(delete(RolePermissionRelation).where(RolePermissionRelation.role_uid == role_uid))
        self.db.add_all(
            RolePermissionRelation(role_uid = role_uid, permission_uid = permission_uid)
            for permission_uid in dict.fromkeys(permission_uids)
        )
        await self.db.flush()

    async def delete(self, role: Role) -> None:
        await self.db.delete(role)
        await self.db.flush()

    async def create_default_roles(self, organization_uid: uuid.UUID) -> dict[str, Role]:
        """Fixed admin / user roles of a new organization."""
        permissions = {p.name: p.uid for p in await self.select_permissions()}
        roles = {}
        for name, permission_names in DEFAULT_ROLE_PERMISSIONS.items():
            roles[name] = await self.create(
                organization_uid, name, DEFAULT_ROLE_DESCRIPTIONS[name],
                [permissions[p] for p in permission_names if p in permissions],
                is_system = True,
            )
        return roles

    async def get_by_name(self, organization_uid: uuid.UUID, name: str) -> Role | None:
        stmt = select(Role).where(Role.organization_uid == organization_uid, Role.name == name)
        return (await self.db.execute(stmt)).scalar_one_or_none()
