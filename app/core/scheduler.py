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
from app.modules.datasets.evapotranspiration_service import EvapotranspirationService
from app.core.task_manager import task_manager
from app.modules.reports.report_service import build_report_service
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class AsyncTaskWrapper:
    def __init__(self, job_type: str = "simulation", override_job = None):
        self.job_type = job_type
        self.override_job = override_job

    def add_task(self, func, *args, **kwargs):
        coro_fn = self.override_job if self.override_job else func
        target_uid = args[0] if args else kwargs.get("uid") or kwargs.get("project_uid") or kwargs.get("dataset_uid")
        task_manager.spawn(self.job_type, target_uid, coro_fn, *args, **kwargs)

async def run_simulation_job(project_uid, mode = "manual", ctx = None):
    try:
        async with async_session() as db:
            project_repo = ProjectRepository(db)
            dataset_repo = DatasetRepository(db)
            sim_repo = SimulationRepository(db)
            basin_repo = BasinRepository(db)
            hydrology_service = HydrologyService(project_repo, dataset_repo, basin_repo)
            sim_service = SimulationService(project_repo, dataset_repo, sim_repo, hydrology_service)
            await sim_service.run_simulation(project_uid, mode = mode, ctx = ctx)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error(f"Error running simulation for project {project_uid}: {e}")
        raise

async def run_calibration_simulation_job(calibration_uid, mode = "manual", ctx = None):
    try:
        async with async_session() as db:
            project_repo = ProjectRepository(db)
            dataset_repo = DatasetRepository(db)
            sim_repo = SimulationRepository(db)
            basin_repo = BasinRepository(db)
            hydrology_service = HydrologyService(project_repo, dataset_repo, basin_repo)
            sim_service = SimulationService(project_repo, dataset_repo, sim_repo, hydrology_service)
            await sim_service.run_calibration_simulation(calibration_uid, mode = mode, ctx = ctx)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error(f"Error running simulation for calibration {calibration_uid}: {e}")
        raise

async def run_normalization_job(dataset_uid, mode = "manual", old_status = "valid", ctx = None):
    try:
        async with async_session() as db:
            dataset_repo = DatasetRepository(db)
            basin_repo = BasinRepository(db)
            et_service = EvapotranspirationService(dataset_repo, basin_repo)
            await et_service.run_normalization(dataset_uid, mode = mode, old_status = old_status, ctx = ctx)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error(f"Error running normalization for dataset {dataset_uid}: {e}")
        raise

async def run_automatic_normalizations():
    try:
        async with async_session() as db:
            dataset_repo = DatasetRepository(db)
            basin_repo = BasinRepository(db)
            dataset_service = DatasetService(dataset_repo, basin_repo)
            wrapper = AsyncTaskWrapper(job_type = "normalization", override_job = run_normalization_job)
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
            wrapper = AsyncTaskWrapper(job_type = "simulation", override_job = run_simulation_job)
            await sim_service.process_automatic_simulations(wrapper)
    except Exception as e:
        logger.error(f"Error in automatic simulations job: {e}")

async def run_automatic_calibration_simulations():
    try:
        async with async_session() as db:
            project_repo = ProjectRepository(db)
            dataset_repo = DatasetRepository(db)
            sim_repo = SimulationRepository(db)
            basin_repo = BasinRepository(db)
            hydrology_service = HydrologyService(project_repo, dataset_repo, basin_repo)
            sim_service = SimulationService(project_repo, dataset_repo, sim_repo, hydrology_service)
            wrapper = AsyncTaskWrapper(job_type = "simulation", override_job = run_calibration_simulation_job)
            await sim_service.process_automatic_calibration_simulations(wrapper)
    except Exception as e:
        logger.error(f"Error in automatic calibration simulations job: {e}")

async def run_report_cleanup():
    try:
        async with async_session() as db:
            await build_report_service(db).cleanup_expired_reports()
            await db.commit()
    except Exception as e:
        logger.error(f"Error in report cleanup job: {e}")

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
    scheduler.add_job(
        run_automatic_calibration_simulations,
        'interval',
        seconds = settings.WORKER_POLL_INTERVAL,
        id = 'automatic_calibration_simulation_job',
        replace_existing = True
    )
    scheduler.add_job(
        run_report_cleanup,
        'interval',
        hours = 1,
        id = 'report_cleanup_job',
        replace_existing = True
    )
    scheduler.start()

def stop_scheduler():
    scheduler.shutdown()

