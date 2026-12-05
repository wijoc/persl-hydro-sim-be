import uuid
from datetime import datetime

from sqlalchemy import Integer, String, Boolean, DateTime, func, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        # Unique among active accounts only (case-insensitive): a deleted account's username / email can be used by a new account.
        # The deleted row stays, so created_by / updated_by / deleted_by elsewhere keep pointing at the person who did it.
        Index("uq_users_username_active", text("lower(username)"), unique = True, postgresql_where = text("deleted_at IS NULL")),
        Index("uq_users_email_active", text("lower(email)"), unique = True, postgresql_where = text("deleted_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    username: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    picture_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_superadmin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false") # sees and manages every organization
    last_organization_uid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="SET NULL"), nullable=True) # pre-selected active organization at login

    # For forgot password flow: one open link per user, a new request replaces it. Empty while no link is open.
    forgot_password_token: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True) # SHA-256 of the emailed token, never the token itself
    forgot_password_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    forgot_password_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True) # last successful reset

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
