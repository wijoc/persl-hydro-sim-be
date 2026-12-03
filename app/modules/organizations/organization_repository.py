import uuid

from sqlalchemy import select, func, update, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization


class OrganizationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_uid(self, organization_uid: uuid.UUID) -> Organization | None:
        stmt = select(Organization).where(Organization.uid == organization_uid, Organization.deleted_at.is_(None))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def name_exists(self, name: str, exclude_uid: uuid.UUID | None = None) -> bool:
        # Names stay unique including soft-deleted organizations (database constraint)
        stmt = select(Organization.uid).where(func.lower(Organization.name) == name.lower())
        if exclude_uid:
            stmt = stmt.where(Organization.uid != exclude_uid)
        return (await self.db.execute(stmt.limit(1))).first() is not None

    async def select_by_filter(self, filters: dict) -> list[Organization]:
        stmt = self._filtered(select(Organization), filters)
        # Dynamic sorting ('order_by' is whitelisted by the service)
        order_column = getattr(Organization, filters.get("order_by", "name"), Organization.name)
        if filters.get("order", "asc") == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Organization.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Organization.uid))
        if filters.get("limit", -1) != -1:
            stmt = stmt.offset(filters["offset"]).limit(filters["limit"])
        return list((await self.db.execute(stmt)).scalars().all())

    async def count_by_filter(self, filters: dict) -> int:
        return (await self.db.execute(self._filtered(select(func.count(Organization.id)), filters))).scalar_one()

    @staticmethod
    def _filtered(stmt, filters: dict):
        stmt = stmt.where(Organization.deleted_at.is_(None))
        if filters.get("search"):
            stmt = stmt.where(Organization.name.ilike(f"%{filters['search']}%"))
        return stmt

    async def create(self, name: str) -> Organization:
        organization = Organization(uid = uuid.uuid7(), name = name)
        self.db.add(organization)
        await self.db.flush()
        await self.db.refresh(organization)
        return organization

    async def update_name(self, organization: Organization, name: str) -> Organization:
        organization.name = name
        await self.db.flush()
        await self.db.refresh(organization)
        return organization

    async def soft_delete(self, organization_uid: uuid.UUID) -> None:
        await self.db.execute(
            update(Organization).where(Organization.uid == organization_uid).values(deleted_at = func.now())
        )
