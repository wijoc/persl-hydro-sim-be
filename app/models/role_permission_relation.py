import uuid

from sqlalchemy import Integer, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RolePermissionRelation(Base):
    __tablename__ = "role_permission_relations"
    __table_args__ = (
        UniqueConstraint("role_uid", "permission_uid", name="uq_role_permission"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.uid", ondelete="CASCADE"), nullable=False)
    permission_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permissions.uid", ondelete="CASCADE"), index=True, nullable=False)
