import uuid
from datetime import datetime

from sqlalchemy import Integer, DateTime, func, ForeignKey, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserOrganizationRelation(Base):
    """User to organization and org's roles pivot table, with the user's role there. Hard-deleted on removal."""
    __tablename__ = "user_organization_relations"
    __table_args__ = (
        UniqueConstraint("user_uid", "organization_uid", name="uq_user_organization"),
        # The role must belong to the same organization as the membership
        ForeignKeyConstraint(
            ["role_uid", "organization_uid"],
            ["roles.uid", "roles.organization_uid"],
            name="fk_user_organization_role_same_org",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    user_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="CASCADE"), nullable=False)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="CASCADE"), index=True, nullable=False)
    role_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
