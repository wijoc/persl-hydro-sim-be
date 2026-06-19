from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.user_router import router as user_router
from app.api.product_router import router as product_router
from app.db.base import Base
from app.db.database import engine, async_session
from app.models.user import User
from app.models.product import Product


async def _seed_dummy_data() -> None:
    """Insert sample rows if the tables are empty."""
    from sqlalchemy import select, func

    async with async_session() as session:
        user_count = await session.scalar(select(func.count()).select_from(User))
        if user_count == 0:
            session.add_all(
                [
                    User(
                        username="johndoe",
                        email="john@example.com",
                        full_name="John Doe",
                    ),
                    User(
                        username="janedoe",
                        email="jane@example.com",
                        full_name="Jane Doe",
                    ),
                    User(
                        username="admin",
                        email="admin@example.com",
                        full_name="Admin User",
                    ),
                ]
            )

        product_count = await session.scalar(
            select(func.count()).select_from(Product)
        )
        if product_count == 0:
            session.add_all(
                [
                    Product(
                        name="Wireless Mouse",
                        description="Ergonomic wireless mouse with USB receiver",
                        price=29.99,
                        stock=150,
                    ),
                    Product(
                        name="Mechanical Keyboard",
                        description="RGB mechanical keyboard with blue switches",
                        price=79.99,
                        stock=75,
                    ),
                    Product(
                        name="USB-C Hub",
                        description="7-in-1 USB-C hub with HDMI and ethernet",
                        price=49.99,
                        stock=200,
                    ),
                    Product(
                        name="Monitor Stand",
                        description="Adjustable aluminium monitor stand",
                        price=39.99,
                        stock=120,
                    ),
                ]
            )

        await session.commit()


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Create tables (dev convenience — replace with Alembic migrations later)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _seed_dummy_data()
    yield


app = FastAPI(
    title="Hydro Simulation API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(user_router, prefix="/api/v1")
app.include_router(product_router, prefix="/api/v1")


@app.get("/")
async def read_root():
    return {"message": "FastAPI is running!"}