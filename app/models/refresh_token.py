import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, func, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RefreshToken(Base):
    """
    One issued refresh token (its JWT `jti`). Every refresh marks the token used and issues a new one in the same
    family (one family = one login). A used token presented again means it was copied: the whole family is revoked.
    """
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True) # the token's jti
    user_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="CASCADE"), index=True, nullable=False)
    family_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True, nullable=False) # the login session, also `sid` in access tokens
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True) # exchanged for a new pair
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True) # logout, password change, reuse detected

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
