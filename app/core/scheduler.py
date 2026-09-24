import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.db.database import async_session
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.basins.basin_repository import BasinRepository
from app.modules.datasets.dataset_service import DatasetService
from app.modules.projects.project_repository import ProjectRepository
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.datasets.hydrology_service import HydrologyService
from app.modules.simulations.simulation_service import SimulationService
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class AsyncTaskWrapper:
    def __init__(self, override_job=None):
        self.override_job = override_job

    def add_task(self, func, *args, **kwargs):
        if self.override_job:
            asyncio.create_task(self.override_job(*args, **kwargs))
        else:
            asyncio.create_task(func(*args, **kwargs))

async def run_simulation_job(project_uid):
    try:
        async with async_session() as db:
            project_repo = ProjectRepository(db)
            dataset_repo = DatasetRepository(db)
            sim_repo = SimulationRepository(db)
            basin_repo = BasinRepository(db)
            hydrology_service = HydrologyService(project_repo, dataset_repo, basin_repo)
            sim_service = SimulationService(project_repo, dataset_repo, sim_repo, hydrology_service)
            await sim_service.run_simulation(project_uid)
    except Exception as e:
        logger.error(f"Error running simulation for project {project_uid}: {e}")

async def run_automatic_normalizations():
    try:
        async with async_session() as db:
            dataset_repo = DatasetRepository(db)
            basin_repo = BasinRepository(db)
            dataset_service = DatasetService(dataset_repo, basin_repo)
            wrapper = AsyncTaskWrapper()
            await dataset_service.process_automatic_normalizations(wrapper)
    except Exception as e:
        logger.error(f"Error in automatic normalizations job: {e}")

async def run_automatic_simulations():
    try:
        async with async_session() as db:
            project_repo = ProjectRepository(db)
            dataset_repo = DatasetRepository(db)
            sim_repo = SimulationRepository(db)
            basin_repo = BasinRepository(db)
            hydrology_service = HydrologyService(project_repo, dataset_repo, basin_repo)
            sim_service = SimulationService(project_repo, dataset_repo, sim_repo, hydrology_service)
            wrapper = AsyncTaskWrapper(override_job = run_simulation_job)
            await sim_service.process_automatic_simulations(wrapper)
    except Exception as e:
        logger.error(f"Error in automatic simulations job: {e}")

scheduler = AsyncIOScheduler()

def start_scheduler():
    scheduler.add_job(
        run_automatic_normalizations, 
        'interval', 
        seconds = settings.WORKER_POLL_INTERVAL,
        id = 'automatic_normalization_job',
        replace_existing = True
    )
    scheduler.add_job(
        run_automatic_simulations,
        'interval',
        seconds = settings.WORKER_POLL_INTERVAL,
        id = 'automatic_simulation_job',
        replace_existing = True
    )
    scheduler.start()

def stop_scheduler():
    scheduler.shutdown()

