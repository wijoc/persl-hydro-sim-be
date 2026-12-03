from contextlib import asynccontextmanager

from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from starlette.exceptions import HTTPException as StarletteHTTPException

from app.modules.auth.auth_router import router as auth_router
from app.modules.organizations.organization_router import router as organization_router
from app.modules.roles.role_router import router as role_router
from app.modules.users.user_router import router as user_router
from app.modules.basins.basin_router import router as basin_router
from app.modules.projects.project_router import router as project_router
from app.modules.datasets.dataset_router import router as dataset_router
from app.modules.soil_types.soil_type_router import router as soil_type_router
from app.modules.land_usages.land_usage_router import router as land_usage_router
from app.modules.simulations.simulation_router import router as simulation_router
from app.modules.system.system_router import router as system_router
from app.modules.settings.infiltration_coefficient_router import router as infiltration_coefficient_router
from app.modules.settings.setting_router import router as setting_router
from app.modules.jobs.router import router as job_router
from app.modules.reports.report_router import router as report_router
from app.modules.users import user_picture
from app.db.base import Base
from app.db.database import engine, async_session
from app.core.config import settings
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.core.scheduler import start_scheduler, stop_scheduler

@asynccontextmanager
async def lifespan(application: FastAPI):
    # Create tables (dev convenience — replace with Alembic migrations later)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Clean up any orphaned running states left over from previous process termination
    async with async_session() as db:
        from sqlalchemy import update
        from app.models.simulation import Simulation
        from app.models.dataset import Dataset
        from app.models.calibration import Calibration
        from app.modules.simulations.schemas.simulation_data import SimulationStatus
        from app.modules.datasets.schemas.dataset_data import DatasetStatus
        from app.modules.projects.schemas.project_data import ProjectStatus
        
        await db.execute(
            update(Simulation)
            .where(Simulation.status == SimulationStatus.RUNNING.value)
            .values(status = SimulationStatus.FAILED.value, error = "Interrupted by server restart")
        )
        await db.execute(
            update(Calibration)
            .where(Calibration.status == ProjectStatus.RUNNING.value)
            .values(status = ProjectStatus.FAILED.value)
        )
        await db.execute(
            update(Dataset)
            .where(Dataset.status == DatasetStatus.NORMALIZING.value)
            .values(status = DatasetStatus.VALID.value)
        )
        await db.commit()

    start_scheduler()
    yield
    stop_scheduler()

app = FastAPI(
    title = "Hydro Simulation API",
    version = "0.1.0",
    lifespan = lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Lets the browser read the report file name
    expose_headers=["Content-Disposition"],
)

# Register global exception handlers.
# These intercept exceptions thrown anywhere in the app and format
# them into our standard ApiError JSON shape instead of FastAPI's default.
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# Register Routes
api_router = APIRouter(prefix = "/api/v1")
api_router.include_router(auth_router)
api_router.include_router(organization_router)
api_router.include_router(role_router)
api_router.include_router(user_router)
api_router.include_router(basin_router)
api_router.include_router(project_router)
api_router.include_router(dataset_router)
api_router.include_router(soil_type_router)
api_router.include_router(land_usage_router)
api_router.include_router(simulation_router)
api_router.include_router(system_router)
api_router.include_router(infiltration_coefficient_router) # before setting_router, "/settings/{key}" would capture it
api_router.include_router(setting_router)
api_router.include_router(job_router)
api_router.include_router(report_router)

app.include_router(api_router)

# Profile pictures: public, unguessable random names, like most avatar hosting (an <img> can't send the bearer token).
# check_dir = False: the directory is created by the first upload
app.mount(user_picture.PICTURE_URL_PREFIX, StaticFiles(directory = user_picture.root(), check_dir = False), name = "pictures")

@app.get("/")
async def read_root():
    return {"message": "FastAPI is running!"}