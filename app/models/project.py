import uuid
from datetime import datetime
from typing import List

from sqlalchemy import String, Integer, Text, DateTime, JSON, Boolean, func, ForeignKey, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        # Target of same-organization composite FKs from scenarios and reports
        UniqueConstraint("uid", "organization_uid", name = "uq_projects_uid_organization"),
        # Basin and parent project must belong to the project's organization
        ForeignKeyConstraint(["basin_uid", "organization_uid"], ["basins.uid", "basins.organization_uid"], name = "fk_projects_basin_same_org"),
        ForeignKeyConstraint(["parent_project_uid", "organization_uid"], ["projects.uid", "projects.organization_uid"], name = "fk_projects_parent_same_org"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    organization_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.uid", ondelete="RESTRICT"), index=True, nullable=False)
    parent_project_uid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.uid", ondelete="CASCADE"), index=True, nullable=True)
    basin_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("basins.uid", ondelete="CASCADE"), index=True, nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    simulation_resolution: Mapped[str] = mapped_column(String(20), nullable=False, default="biweekly") # value : biweekly, monthly
    methods: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    is_scenario: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.uid", ondelete="SET NULL"), index=True, nullable=True)