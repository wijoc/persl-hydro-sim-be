import uuid
import asyncio

from sqlalchemy import select

from app.db.database import async_session

from app.models.setting import Setting
from app.modules.settings.schemas.setting_data import SETTING_DEFINITIONS


async def seed_settings() -> None:
    """Insert default settings for every registered key that does not exist yet.
       Existing keys are skipped, so values changed by admin are never overwritten.
    """
    async with async_session() as session:
        # Key is unique, only insert keys that do not exist yet
        existing_keys = set((await session.scalars(select(Setting.key))).all())

        settings = [
            Setting(
                uid = uuid.uuid7(),
                group = definition.group.value,
                key = key,
                value = definition.to_storage(definition.default_value),
                description = definition.description,
            )
            for key, definition in SETTING_DEFINITIONS.items()
            if key not in existing_keys
        ]

        if settings:
            session.add_all(settings)
            await session.commit()
            print(f"Settings seeded successfully ({len(settings)} added, {len(existing_keys)} already exist).")
        else:
            print("Settings already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_settings())
