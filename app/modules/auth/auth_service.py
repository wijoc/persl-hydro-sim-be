import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.config import settings
from app.core.security import (
    TokenError, TokenType, TokenValidationError,
    create_access_token, create_refresh_token, decode_token, get_password_hash, verify_password,
)
from app.dependencies.auth import AuthContext, resolve_auth_context, token_error
from app.models.user import User
from app.modules.auth.schemas import (
    SUPERADMIN_ROLE_NAME, SUPERADMIN_ROLE_UID, SessionRole, SessionUser, LoginRequest, RefreshRequest, UpdateMeRequest, OrganizationMembership, SessionResponse, SwitchOrganizationRequest, TokenResponse,
)
from app.modules.auth.refresh_token_repository import RefreshTokenRepository
from app.modules.organizations.organization_repository import OrganizationRepository
from app.modules.users.schemas import RoleSummary
from app.modules.users.user_repository import UserRepository

# A just-used refresh token is accepted again for this long without counting as reuse:
# two browser tabs refreshing at the same moment must not log the user out
REFRESH_REUSE_GRACE = timedelta(seconds = 10)


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.organizations = OrganizationRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self.users.get_by_login(data.login.strip())

        # verify_password also runs for a missing user
        # This so both failures take the same time and look the same
        if not verify_password(data.password, user.password if user else None):
            raise HTTPException(status_code = status.HTTP_401_UNAUTHORIZED, detail = message("auth.invalid_credentials"))

        await self.refresh_tokens.delete_expired(user.uid)

        # Every login starts a new session (refresh token family)
        context = await self._initial_context(user, session_uid = uuid.uuid7())

        return await self._issue_tokens(context)

    async def refresh(self, data: RefreshRequest) -> TokenResponse:
        """Exchanges a refresh token for a new access + refresh token pair (rotation)."""
        claims = self._decode_refresh_token(data.refresh_token)

        stored = await self.refresh_tokens.get_for_update(claims.token_uid)
        if not stored or stored.revoked_at or stored.user_uid != claims.user_uid or stored.family_uid != claims.session_uid:
            raise token_error(TokenError.TOKEN_NO_LONGER_VALID)

        if stored.used_at is None:
            await self.refresh_tokens.mark_used(stored)
        elif datetime.now(timezone.utc) - stored.used_at > REFRESH_REUSE_GRACE:
            # For case : the token was copied. End the whole session for the thief and the owner.
            # Revoke the token
            await self.refresh_tokens.revoke_family(stored.family_uid)
            await self.db.commit()

            raise token_error(TokenError.TOKEN_NO_LONGER_VALID)

        user = await self.users.get_by_uid(claims.user_uid)
        if not user:
            raise token_error(TokenError.TOKEN_NO_LONGER_VALID)

        # Lost access to the token's organization : fall back to one the user can still access
        context = await resolve_auth_context(self.db, user, claims.organization_uid, claims.session_uid)
        if not context:
            context = await self._initial_context(user, claims.session_uid)

        return await self._issue_tokens(context)

    async def logout(self, data: RefreshRequest) -> None:
        """Ends the session of this refresh token. Issued access tokens stay valid until they expire (max 15 min)."""
        claims = self._decode_refresh_token(data.refresh_token)
        await self.refresh_tokens.revoke_family(claims.session_uid)

    async def switch_organization(self, auth: AuthContext, data: SwitchOrganizationRequest) -> TokenResponse:
        if data.organization_uid is None and not auth.is_superadmin:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("auth.organization_required"))

        context = await resolve_auth_context(self.db, auth.user, data.organization_uid, auth.session_uid)
        if not context:
            # Same answer for "doesn't exist" and "not member of" to avoid revealing other organizations
            # I believe OWASP recommend this, not sure if this is partical for this, lol.
            raise HTTPException(status_code = status.HTTP_403_FORBIDDEN, detail = message("auth.not_a_member"))

        await self.users.update(auth.user, last_organization_uid = data.organization_uid)

        return await self._issue_tokens(context)

    async def session(self, auth: AuthContext) -> SessionResponse:
        return SessionResponse(**await self._session_fields(auth))

    async def update_me(self, auth: AuthContext, data: UpdateMeRequest) -> SessionResponse:
        fields = data.model_dump(include = {"full_name", "picture_id"}, exclude_unset = True)

        if data.new_password is not None:
            if not data.current_password or not verify_password(data.current_password, auth.user.password):
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = {"message": message("auth.wrong_password"), "errors": {"currentPassword": [message("auth.wrong_password")]}},
                )

            fields["password"] = get_password_hash(data.new_password)

            # Log out every other device; this session stays logged in
            await self.refresh_tokens.revoke_user(auth.user.uid, except_family_uid = auth.session_uid)

        await self.users.update(auth.user, **fields)

        return await self.session(auth)

    @staticmethod
    def _decode_refresh_token(token: str):
        try:
            return decode_token(token, TokenType.REFRESH)
        except TokenValidationError as e:
            raise token_error(e.error)

    async def _initial_context(self, user: User, session_uid: uuid.UUID) -> AuthContext:
        """
        Organization selected at login: the last used one if still accessible, otherwise the only membership.
        With several memberships and no valid last one, no organization is selected and the client must switch.
        A superadmin without a last organization starts in "all organizations".
        """
        if user.last_organization_uid:
            context = await resolve_auth_context(self.db, user, user.last_organization_uid, session_uid)
            if context:
                return context

        memberships = await self.users.select_organizations_of_user(user.uid)
        if len(memberships) == 1 and not user.is_superadmin:
            return await resolve_auth_context(self.db, user, memberships[0][0].uid, session_uid)

        return await resolve_auth_context(self.db, user, None, session_uid)

    async def _issue_tokens(self, context: AuthContext) -> TokenResponse:
        fields = await self._session_fields(context)
        user = context.user

        access_token, expires_in = create_access_token(
            user.uid,
            context.organization_uid,
            context.session_uid,
            claims = {
                "username": user.username,
                "is_superadmin": context.is_superadmin,
                "role": context.role.name if context.role else None,
                "permissions": fields["permissions"],
            },
        )

        token_uid = uuid.uuid7()
        refresh_token, refresh_expires_at = create_refresh_token(user.uid, context.organization_uid, context.session_uid, token_uid)
        await self.refresh_tokens.create(token_uid, user.uid, context.session_uid, refresh_expires_at)

        return TokenResponse(
            access_token = access_token,
            expires_in = expires_in,
            refresh_token = refresh_token,
            refresh_expires_in = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            **fields,
        )

    async def _session_fields(self, context: AuthContext) -> dict:
        role = RoleSummary.model_validate(context.role) if context.role else None
        organizations = [
            OrganizationMembership(uid = organization.uid, name = organization.name, role = RoleSummary.model_validate(member_role))
            for organization, member_role in await self.users.select_organizations_of_user(context.user.uid)
        ]

        active = None
        if context.organization_uid:
            active = next((o for o in organizations if o.uid == context.organization_uid), None)
            if active is None:
                # Superadmin inside an organization they're not a member of
                organization = await self.organizations.get_by_uid(context.organization_uid)
                active = OrganizationMembership(uid = organization.uid, name = organization.name, role = role)

        user = SessionUser.model_validate(context.user)
        if context.is_superadmin:
            user.role = SessionRole(uid = SUPERADMIN_ROLE_UID, name = SUPERADMIN_ROLE_NAME)
        elif role:
            user.role = SessionRole(uid = role.uid, name = role.name)
        return {
            "user": user,
            "organization": active,
            "permissions": sorted(context.permissions),
            "organizations": organizations,
        }
