import uuid
import asyncio
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.user import User
from app.core.security import get_password_hash

async def seed_users() -> None:
    """Insert sample users if the table is empty."""
    async with async_session() as session:
        user_count = await session.scalar(select(func.count()).select_from(User))
        if user_count == 0:
            session.add_all(
                [
                    User(
                        uid=uuid.uuid7(),
                        username="adminDev",
                        email="admin@admin.com",
                        password=get_password_hash("qwerty123"),
                        full_name="Admin Development",
                    ),
                ]
            )
            await session.commit()
            print("Users seeded successfully.")
        else:
            print("Users already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_users())
