from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantScope, set_tenant_scope
from app.dependencies.auth import AuthContext, get_auth_context, get_session

__all__ = ["get_db", "get_session"]


async def get_db(
    session: Annotated[AsyncSession, Depends(get_session)],
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> AsyncSession:
    """
    Request session for organization data: requires a valid token and restricts every query on tenant
    tables to the active organization (see app.core.tenancy). Use get_session only where no user is
    authenticated yet (login).
    """
    set_tenant_scope(session, TenantScope(
        organization_uid = auth.organization_uid,
        all_organizations = auth.is_superadmin and auth.organization_uid is None,
    ))
    return session
