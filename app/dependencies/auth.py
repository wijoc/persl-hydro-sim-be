import uuid
from dataclasses import dataclass
from typing import Annotated, AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.permissions import ALL_PERMISSION_NAMES
from app.core.security import TokenError, TokenType, TokenValidationError, decode_token
from app.db.database import async_session
from app.models.role import Role
from app.models.user import User

_bearer = HTTPBearer(auto_error = False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Plain request session, committed when the request succeeds. Not organization-scoped."""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@dataclass(frozen = True)
class AuthContext:
    user: User
    # Active organization; None for a superadmin viewing all organizations (or a user without one)
    organization_uid: uuid.UUID | None
    role: Role | None
    permissions: frozenset[str]
    # Login session (refresh token family) the request belongs to; None outside a token-based request
    session_uid: uuid.UUID | None = None

    @property
    def is_superadmin(self) -> bool:
        return self.user.is_superadmin

    def has(self, permission: str) -> bool:
        return self.is_superadmin or permission in self.permissions


async def resolve_auth_context(
    db: AsyncSession, user: User, organization_uid: uuid.UUID | None, session_uid: uuid.UUID | None = None,
) -> AuthContext | None:
    """
    Current role and permissions of `user` in `organization_uid`, read from the database (never from the token),
    so a removed member, deleted organization or changed role takes effect on the next request.
    Returns None when the user may not act in that organization.
    """
    from app.modules.organizations.organization_repository import OrganizationRepository
    from app.modules.roles.role_repository import RoleRepository
    from app.modules.users.user_repository import UserRepository

    if organization_uid is None:
        return AuthContext(user, None, None, ALL_PERMISSION_NAMES if user.is_superadmin else frozenset(), session_uid)

    if not await OrganizationRepository(db).get_by_uid(organization_uid):
        return None

    membership = await UserRepository(db).get_membership(user.uid, organization_uid)
    if user.is_superadmin:
        # Superadmin may enter any organization, membership or not
        role = await RoleRepository(db).get_by_uid(membership.role_uid, organization_uid) if membership else None
        return AuthContext(user, organization_uid, role, ALL_PERMISSION_NAMES, session_uid)
    if not membership:
        return None

    role_repository = RoleRepository(db)
    role = await role_repository.get_by_uid(membership.role_uid, organization_uid)
    permissions = frozenset(await role_repository.select_permission_names(membership.role_uid))
    return AuthContext(user, organization_uid, role, permissions, session_uid)


def token_error(error: TokenError) -> HTTPException:
    """401 with the TokenError as `code`, and the WWW-Authenticate header of RFC 6750."""
    challenge = "Bearer" if error is TokenError.TOKEN_NOT_FOUND else 'Bearer error="invalid_token"'
    return HTTPException(
        status_code = status.HTTP_401_UNAUTHORIZED,
        detail = {"message": message(f"auth.{error.name.lower()}"), "code": int(error)},
        headers = {"WWW-Authenticate": challenge},
    )


async def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> AuthContext:
    from app.modules.users.user_repository import UserRepository

    if not credentials:
        raise token_error(TokenError.TOKEN_NOT_FOUND)
    try:
        claims = decode_token(credentials.credentials, TokenType.ACCESS)
    except TokenValidationError as e:
        raise token_error(e.error)

    user = await UserRepository(db).get_by_uid(claims.user_uid)
    if not user:
        # Account deleted since the token was issued
        raise token_error(TokenError.TOKEN_NO_LONGER_VALID)

    context = await resolve_auth_context(db, user, claims.organization_uid, claims.session_uid)
    if not context:
        # Membership or organization is gone: a refresh lands the user in an organization they can still access
        raise token_error(TokenError.ORGANIZATION_ACCESS_REVOKED)
    return context


def require_permission(permission: str):
    """Route dependency: `dependencies = [Depends(require_permission(BASIN_READ))]`."""
    if permission not in ALL_PERMISSION_NAMES:
        raise ValueError(f"Unknown permission '{permission}'")

    async def _check(auth: Annotated[AuthContext, Depends(get_auth_context)]) -> AuthContext:
        if not auth.has(permission):
            raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("general.forbidden"))
        return auth

    return _check


async def require_superadmin(auth: Annotated[AuthContext, Depends(get_auth_context)]) -> AuthContext:
    if not auth.is_superadmin:
        raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("general.forbidden"))
    return auth


# Any logged-in user, e.g. reading global reference data
require_auth = get_auth_context

CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
