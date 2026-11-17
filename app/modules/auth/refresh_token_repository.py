import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, uid: uuid.UUID, user_uid: uuid.UUID, family_uid: uuid.UUID, expires_at: datetime) -> RefreshToken:
        token = RefreshToken(uid = uid, user_uid = user_uid, family_uid = family_uid, expires_at = expires_at)
        self.db.add(token)
        await self.db.flush()
        return token

    async def get_for_update(self, uid: uuid.UUID) -> RefreshToken | None:
        # Row lock : two concurrent refreshes with the same token run one after the other
        stmt = select(RefreshToken).where(RefreshToken.uid == uid).with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def mark_used(self, token: RefreshToken) -> None:
        # Python time, not now() : the value is compared again in the reuse grace window
        token.used_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def revoke_family(self, family_uid: uuid.UUID) -> None:
        await self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_uid == family_uid, RefreshToken.revoked_at.is_(None))
            .values(revoked_at = func.now())
        )

    async def revoke_user(self, user_uid: uuid.UUID, except_family_uid: uuid.UUID | None = None) -> None:
        """Ends every login session of the user, optionally keeping the current one."""
        stmt = update(RefreshToken).where(RefreshToken.user_uid == user_uid, RefreshToken.revoked_at.is_(None))
        if except_family_uid:
            stmt = stmt.where(RefreshToken.family_uid != except_family_uid)
        await self.db.execute(stmt.values(revoked_at = func.now()))

    async def delete_expired(self, user_uid: uuid.UUID) -> None:
        # For housekeeping on login, keeps the table at a few rows per active session
        await self.db.execute(delete(RefreshToken).where(RefreshToken.user_uid == user_uid, RefreshToken.expires_at < func.now()))
