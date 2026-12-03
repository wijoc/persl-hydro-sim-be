from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func
from sqlalchemy.dialects.postgresql import insert as pg_insert

import uuid

from app.models.setting import Setting

import logging

logger = logging.getLogger(__name__)


# Personal Notes :
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class SettingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _apply_filters(self, stmt, filters: dict):
        group = filters.get("group")
        if group:
            stmt = stmt.where(Setting.group == group)

        search = filters.get("search")
        if search:
            stmt = stmt.where(Setting.key.ilike(f"%{search}%") | Setting.description.ilike(f"%{search}%"))

        return stmt

    async def select_settings_by_filter(self, filters: dict) -> list[Setting]:
        stmt = self._apply_filters(select(Setting), filters)

        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "asc")
        order_column = getattr(Setting, order_by, Setting.created_at)

        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Setting.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Setting.uid))

        # limit -1 : return all settings
        limit = filters.get("limit", 10)
        if limit and limit > 0:
            stmt = stmt.offset(filters.get("offset", 0)).limit(limit)

        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_settings_by_filter(self, filters: dict) -> int:
        stmt = self._apply_filters(select(func.count(Setting.uid)), filters)
        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def get_setting_by_key(self, key: str) -> Setting | None:
        stmt = select(Setting).where(Setting.key == key)
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def upsert_setting(self, group: str, key: str, value, description: str | None, default_description: str | None) -> Setting:
        # INSERT ... ON CONFLICT (key) DO UPDATE : atomic, safe when 2 requests store the same new key
        # New row : description or default description. Existing row : description only replaced when sent
        stmt = pg_insert(Setting).values(
            uid = uuid.uuid7(),
            group = group,
            key = key,
            value = value,
            description = description or default_description,
        )
        update_values = {"value": stmt.excluded.value, "updated_at": func.now()}
        if description:
            update_values["description"] = stmt.excluded.description

        stmt = (
            stmt.on_conflict_do_update(index_elements = [Setting.key], set_ = update_values)
            .returning(Setting)
            .execution_options(populate_existing = True)
        )
        result = await self.db.execute(stmt)
        return result.scalars().one()
