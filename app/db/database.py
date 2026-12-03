import os

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession

from app.core.config import settings

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://root:inipassword@127.0.0.1:5432/persl-hydro-simulation",
)

# Convert standard postgresql:// to postgresql+asyncpg:// if needed
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# Strip query params that asyncpg doesn't understand (e.g. serverVersion, charset)
DATABASE_URL = DATABASE_URL.split("?")[0]

# echo logs every SQL statement: useful in development, noise and CPU in production
engine = create_async_engine(DATABASE_URL, echo=settings.DEBUG_MODE, pool_pre_ping=True)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
