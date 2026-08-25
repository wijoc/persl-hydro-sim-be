import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.db.database import async_session
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.basins.basin_repository import BasinRepository
from app.modules.datasets.dataset_service import DatasetService
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class AsyncTaskWrapper:
    def add_task(self, func, *args, **kwargs):
        asyncio.create_task(func(*args, **kwargs))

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

scheduler = AsyncIOScheduler()

def start_scheduler():
    scheduler.add_job(
        run_automatic_normalizations, 
        'interval', 
        seconds=settings.WORKER_POLL_INTERVAL,
        id='automatic_normalization_job',
        replace_existing=True
    )
    scheduler.start()

def stop_scheduler():
    scheduler.shutdown()
