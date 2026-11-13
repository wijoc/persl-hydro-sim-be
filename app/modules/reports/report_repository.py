import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.report import Report


class ReportRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _active(self):
        # Reports of deleted projects disappear with the project
        return (
            select(Report)
            .join(Project, Project.uid == Report.project_uid)
            .where(Report.deleted_at.is_(None), Project.deleted_at.is_(None))
        )

    async def insert(self, report: Report) -> Report:
        self.db.add(report)
        await self.db.flush()
        await self.db.refresh(report)
        return report

    async def get_by_uid(self, uid: uuid.UUID) -> Report | None:
        return await self.db.scalar(self._active().where(Report.uid == uid))

    async def get_for_update(self, uid: uuid.UUID) -> Report | None:
        return await self.db.scalar(self._active().where(Report.uid == uid).with_for_update(of = Report))

    async def select_by_project(self, project_uid: uuid.UUID, limit: int, offset: int) -> list[Report]:
        stmt = self._active().where(Report.project_uid == project_uid).order_by(Report.created_at.desc(), Report.id.desc())
        if limit > 0:
            stmt = stmt.limit(limit).offset(offset)
        return list((await self.db.scalars(stmt)).all())

    async def count_by_project(self, project_uid: uuid.UUID) -> int:
        stmt = self._active().where(Report.project_uid == project_uid).with_only_columns(func.count(Report.id))
        return await self.db.scalar(stmt) or 0

    async def select_expired_for_update(self, now: datetime) -> list[Report]:
        # SKIP LOCKED: a report being deleted by a request at the same time is left for the next run
        stmt = (
            select(Report)
            .where(Report.deleted_at.is_(None), Report.expires_at <= now)
            .with_for_update(skip_locked = True)
        )
        return list((await self.db.scalars(stmt)).all())

    async def soft_delete(self, uids: list[uuid.UUID], now: datetime) -> None:
        if uids:
            await self.db.execute(update(Report).where(Report.uid.in_(uids)).values(deleted_at = now))
