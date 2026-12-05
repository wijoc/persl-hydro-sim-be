import uuid

from sqlalchemy import select, func, or_, update, delete, null, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.role import Role
from app.models.user import User
from app.models.user_organization_relation import UserOrganizationRelation


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # --- users

    async def get_by_uid(self, user_uid: uuid.UUID) -> User | None:
        stmt = select(User).where(User.uid == user_uid, User.deleted_at.is_(None))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_by_login(self, login: str) -> User | None:
        """Login accepts username or email, both compared case-insensitively."""
        login = login.lower()
        stmt = select(User).where(
            or_(func.lower(User.username) == login, func.lower(User.email) == login),
            User.deleted_at.is_(None),
        )
        return (await self.db.execute(stmt.limit(1))).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.lower(), User.deleted_at.is_(None))
        return (await self.db.execute(stmt.limit(1))).scalar_one_or_none()

    async def get_by_forgot_password_token_for_update(self, token_hash: str) -> User | None:
        """User with this open, unexpired reset link. Row lock: the same link submitted twice resets only once."""
        stmt = (
            select(User)
            .where(
                User.forgot_password_token == token_hash,
                User.forgot_password_expires_at > func.now(),
                User.deleted_at.is_(None),
            )
            .with_for_update()
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def select_taken_fields(self, username: str | None, email: str | None, exclude_uid: uuid.UUID | None = None) -> set[str]:
        """Which of username / email already belong to another active account (deleted accounts free them, see User)."""
        taken = set()
        for field, value in (("username", username), ("email", email)):
            if value is None:
                continue
            column = getattr(User, field)
            stmt = select(User.uid).where(func.lower(column) == value.lower(), User.deleted_at.is_(None))
            if exclude_uid:
                stmt = stmt.where(User.uid != exclude_uid)
            if (await self.db.execute(stmt.limit(1))).first():
                taken.add(field)
        return taken

    async def create(self, **fields) -> User:
        user = User(uid = uuid.uuid7(), **fields)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update(self, user: User, **fields) -> User:
        for key, value in fields.items():
            setattr(user, key, value)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def soft_delete(self, user_uid: uuid.UUID) -> None:
        await self.db.execute(update(User).where(User.uid == user_uid).values(deleted_at = func.now()))
        # A deleted account keeps no organization access
        await self.db.execute(delete(UserOrganizationRelation).where(UserOrganizationRelation.user_uid == user_uid))

    # --- listing

    def _members_stmt(self, organization_uid: uuid.UUID | None):
        """Users with their role in `organization_uid`; every user (role empty) when None."""
        if organization_uid is None:
            return select(User, null().label("role")).where(User.deleted_at.is_(None))
        return (
            select(User, Role)
            .join(UserOrganizationRelation, UserOrganizationRelation.user_uid == User.uid)
            .join(Role, Role.uid == UserOrganizationRelation.role_uid)
            .where(UserOrganizationRelation.organization_uid == organization_uid, User.deleted_at.is_(None))
        )

    @staticmethod
    def _search(stmt, search: str | None):
        if search:
            pattern = f"%{search}%"
            stmt = stmt.where(or_(User.username.ilike(pattern), User.email.ilike(pattern), User.full_name.ilike(pattern)))
        return stmt

    async def select_members(self, organization_uid: uuid.UUID | None, filters: dict) -> list[tuple[User, Role | None]]:
        stmt = self._search(self._members_stmt(organization_uid), filters.get("search"))
        # Dynamic sorting ('order_by' is whitelisted by the service)
        order_column = getattr(User, filters.get("order_by", "username"), User.username)
        if filters.get("order", "asc") == "desc":
            stmt = stmt.order_by(desc(order_column), desc(User.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(User.uid))
        if filters.get("limit", -1) != -1:
            stmt = stmt.offset(filters["offset"]).limit(filters["limit"])
        return [(row[0], row[1]) for row in (await self.db.execute(stmt)).all()]

    async def count_members(self, organization_uid: uuid.UUID | None, filters: dict) -> int:
        stmt = self._search(self._members_stmt(organization_uid), filters.get("search"))
        return (await self.db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()

    async def get_member(self, organization_uid: uuid.UUID | None, user_uid: uuid.UUID) -> tuple[User, Role | None] | None:
        row = (await self.db.execute(self._members_stmt(organization_uid).where(User.uid == user_uid))).first()
        return (row[0], row[1]) if row else None

    # --- memberships

    async def get_membership(self, user_uid: uuid.UUID, organization_uid: uuid.UUID) -> UserOrganizationRelation | None:
        stmt = select(UserOrganizationRelation).where(
            UserOrganizationRelation.user_uid == user_uid,
            UserOrganizationRelation.organization_uid == organization_uid,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def select_organizations_of_user(self, user_uid: uuid.UUID) -> list[tuple[Organization, Role]]:
        """Active organizations the user is a member of, with the user's role in each."""
        stmt = (
            select(Organization, Role)
            .join(UserOrganizationRelation, UserOrganizationRelation.organization_uid == Organization.uid)
            .join(Role, Role.uid == UserOrganizationRelation.role_uid)
            .where(UserOrganizationRelation.user_uid == user_uid, Organization.deleted_at.is_(None))
            .order_by(Organization.name.asc())
        )
        return [(row[0], row[1]) for row in (await self.db.execute(stmt)).all()]

    async def add_membership(self, user_uid: uuid.UUID, organization_uid: uuid.UUID, role_uid: uuid.UUID) -> UserOrganizationRelation:
        membership = UserOrganizationRelation(uid = uuid.uuid7(), user_uid = user_uid, organization_uid = organization_uid, role_uid = role_uid)
        self.db.add(membership)
        await self.db.flush()
        return membership

    async def set_membership_role(self, membership: UserOrganizationRelation, role_uid: uuid.UUID) -> None:
        membership.role_uid = role_uid
        await self.db.flush()

    async def delete_membership(self, membership: UserOrganizationRelation) -> None:
        await self.db.delete(membership)
        await self.db.flush()
