"""
Permissions, the default organization "Demo Organization" (with its admin / user roles) and the first superadmin.

Superadmin credentials come from SEED_SUPERADMIN_USERNAME / SEED_SUPERADMIN_EMAIL / SEED_SUPERADMIN_PASSWORD;
without a password one is generated and printed once.
Idempotent: run it again after adding permissions to app/core/permissions.py to sync them.
"""
import asyncio
import secrets
import uuid
from contextlib import asynccontextmanager

from sqlalchemy import select

from app.core.config import settings
from app.core.permissions import PERMISSIONS
from app.core.security import get_password_hash
from app.core.tenancy import TenantScope, set_tenant_scope
from app.db.database import async_session
from app.models.organization import Organization
from app.models.permission import Permission
from app.models.user import User
from app.modules.roles.role_repository import RoleRepository

# First organization, also the one every data seeder (basins, datasets, projects...) writes into
DEFAULT_ORGANIZATION_NAME = "Demo Organization"


async def _sync_permissions(session) -> None:
    existing = {p.name: p for p in (await session.scalars(select(Permission))).all()}
    for definition in PERMISSIONS:
        permission = existing.get(definition.name)
        if permission:
            permission.description = definition.description
            permission.only_superadmin_grant = definition.only_superadmin_grant
        else:
            session.add(Permission(
                uid = uuid.uuid7(),
                name = definition.name,
                description = definition.description,
                only_superadmin_grant = definition.only_superadmin_grant,
            ))
    await session.flush()
    # Permissions removed from the catalog are left in place: roles may still reference them, and code no longer checks them
    print(f"Permissions synced ({len(PERMISSIONS)}).")


async def _default_organization(session) -> Organization:
    organization = await session.scalar(select(Organization).where(Organization.name == DEFAULT_ORGANIZATION_NAME))
    if not organization:
        organization = Organization(uid = uuid.uuid7(), name = DEFAULT_ORGANIZATION_NAME)
        session.add(organization)
        await session.flush()
        await RoleRepository(session).create_default_roles(organization.uid)
        print(f"Organization '{DEFAULT_ORGANIZATION_NAME}' created with default roles.")
    return organization


async def _superadmin(session) -> None:
    if await session.scalar(select(User.uid).where(User.is_superadmin.is_(True)).limit(1)):
        print("A superadmin already exists. Skipping.")
        return

    username = settings.SEED_SUPERADMIN_USERNAME
    email = settings.SEED_SUPERADMIN_EMAIL
    password = settings.SEED_SUPERADMIN_PASSWORD
    generated = not password
    if generated:
        password = secrets.token_urlsafe(12)

    session.add(User(
        uid = uuid.uuid7(),
        username = username,
        email = email.lower(),
        password = get_password_hash(password),
        full_name = "Super Admin",
        is_superadmin = True,
    ))
    await session.flush()
    print(f"Superadmin '{username}' created." + (f" Generated password (shown once): {password}" if generated else ""))


async def seed_access() -> None:
    async with async_session() as session:
        await _sync_permissions(session)
        await _default_organization(session)
        await _superadmin(session)
        await session.commit()


@asynccontextmanager
async def default_organization_session():
    """Seeder session scoped like a request of the default organization: reads are limited to it and new
    basins / datasets / projects / reports are stamped with it."""
    async with async_session() as session:
        organization_uid = await session.scalar(select(Organization.uid).where(Organization.name == DEFAULT_ORGANIZATION_NAME))
        if not organization_uid:
            raise RuntimeError("Default organization missing, run seed_access (access_seeder) first.")
        set_tenant_scope(session, TenantScope(organization_uid))
        yield session


if __name__ == "__main__":
    asyncio.run(seed_access())
