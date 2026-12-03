import uuid
from datetime import datetime

from sqlalchemy import Integer, String, Text, Boolean, DateTime, func, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Role(Base):
    """A role always belongs to one organization; superadmin is users.is_superadmin, not a role. Hard-deleted, blocked while assigned."""
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("organization_uid", "name", name="uq_roles_organization_name"),
        # Target of the composite FK in user_organization_relations, so a membership can only use a role of its own organization
        UniqueConstraint("uid", "organization_uid", name="uq_roles_uid_organization"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false") # default admin / user roles, only superadmin may delete

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
