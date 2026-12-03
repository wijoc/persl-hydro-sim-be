"""
Development accounts: two extra organizations, an admin and a user in each, and one admin who belongs to both.

Every account gets the password SEED_USER_PASSWORD (default "password123").
Only runs when APP_ENV is "dev". Idempotent: existing organizations, accounts and memberships are left as they are.
Run on its own with: python -m app.db.seeders.user_seeder (after access_seeder).
"""
import asyncio
import uuid

from sqlalchemy import select

from app.core.config import settings
from app.core.permissions import ROLE_ADMIN, ROLE_USER
from app.core.security import get_password_hash
from app.db.seeders.access_seeder import DEFAULT_ORGANIZATION_NAME
from app.db.database import async_session
from app.models.organization import Organization
from app.models.user import User
from app.modules.roles.role_repository import RoleRepository
from app.modules.users.user_repository import UserRepository

# Holds all seeded data; created by access_seeder. Testing Organization stays empty.
DEMO_ORGANIZATION = DEFAULT_ORGANIZATION_NAME
TESTING_ORGANIZATION = "Testing Organization"

# username, full name, {organization: role}
USERS = [
    ("demo_admin", "Demo Admin", {DEMO_ORGANIZATION: ROLE_ADMIN}),
    ("demo_user", "Demo User", {DEMO_ORGANIZATION: ROLE_USER}),
    ("testing_admin", "Testing Admin", {TESTING_ORGANIZATION: ROLE_ADMIN}),
    ("testing_user", "Testing User", {TESTING_ORGANIZATION: ROLE_USER}),
    ("multi_admin", "Multi Organization Admin", {DEMO_ORGANIZATION: ROLE_ADMIN, TESTING_ORGANIZATION: ROLE_ADMIN}),
]


async def _organization(session, name: str) -> Organization:
    organization = await session.scalar(select(Organization).where(Organization.name == name, Organization.deleted_at.is_(None)))
    if not organization:
        organization = Organization(uid = uuid.uuid7(), name = name)
        session.add(organization)
        await session.flush()
        await RoleRepository(session).create_default_roles(organization.uid)
        print(f"Organization '{name}' created with default roles.")
    return organization


async def seed_users() -> None:
    if settings.APP_ENV != "dev":
        print(f"APP_ENV is '{settings.APP_ENV}', not 'dev'. Skipping development accounts.")
        return

    password_hash = get_password_hash(settings.SEED_USER_PASSWORD)

    async with async_session() as session:
        roles = RoleRepository(session)
        users = UserRepository(session)
        organizations = {name: await _organization(session, name) for name in (DEMO_ORGANIZATION, TESTING_ORGANIZATION)}

        for username, full_name, memberships in USERS:
            user = await session.scalar(select(User).where(User.username == username))
            if user:
                print(f"User '{username}' already exists.")
            else:
                user = await users.create(
                    username = username,
                    email = f"{username}@example.com",
                    password = password_hash,
                    full_name = full_name,
                )
                print(f"User '{username}' created.")

            for organization_name, role_name in memberships.items():
                organization = organizations[organization_name]
                if await users.get_membership(user.uid, organization.uid):
                    continue
                role = await roles.get_by_name(organization.uid, role_name)
                await users.add_membership(user.uid, organization.uid, role.uid)
                print(f"  '{username}' added to '{organization_name}' as {role_name}.")

        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed_users())
