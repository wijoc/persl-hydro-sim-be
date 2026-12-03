import asyncio
from datetime import datetime, timezone
from enum import Enum
import logging
from typing import Any, Callable
import uuid

logger = logging.getLogger(__name__)


class WorkerStatus(str, Enum):
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class JobType(str, Enum):
    SIMULATION = "simulation"
    NORMALIZATION = "normalization"


class TaskContext:
    def __init__(self, job_id: uuid.UUID, job_type: str, target_uid: uuid.UUID):
        self.job_id = job_id
        self.job_type = job_type
        self.target_uid = target_uid
        self.status = WorkerStatus.RUNNING
        self.started_at = datetime.now(timezone.utc)
        self.completed_at: datetime | None = None
        self.error: str | None = None
        self.pause_event = asyncio.Event()
        self.pause_event.set()
        self.task: asyncio.Task | None = None

    async def checkpoint(self) -> None:
        # check if task has cancellation requested
        current_task = asyncio.current_task()
        if current_task and current_task.cancelling() > 0:
            raise asyncio.CancelledError()
        # yield to event loop or block if worker is paused
        await self.pause_event.wait()


class TaskManager:
    def __init__(self):
        self._jobs: dict[uuid.UUID, TaskContext] = {}

    def spawn(
        self,
        job_type: str,
        target_uid: uuid.UUID,
        coro_fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any
    ) -> TaskContext:
        active = self.get_active_job_by_target(target_uid)
        if active:
            logger.info(f"Target {target_uid} already has active {job_type} job ({active.job_id}). Reusing.")
            return active

        job_id = uuid.uuid4()
        ctx = TaskContext(job_id=job_id, job_type=job_type, target_uid=target_uid)
        self._jobs[job_id] = ctx

        async def _runner():
            try:
                await coro_fn(*args, ctx=ctx, **kwargs)
                ctx.status = WorkerStatus.COMPLETED
            except asyncio.CancelledError:
                ctx.status = WorkerStatus.CANCELLED
                logger.info(f"[{job_id}] Worker {job_type} for target {target_uid} cancelled.")
            except Exception as e:
                ctx.status = WorkerStatus.FAILED
                ctx.error = str(e)
                logger.error(f"[{job_id}] Worker {job_type} for target {target_uid} failed: {e}")
            finally:
                ctx.completed_at = datetime.now(timezone.utc)

        ctx.task = asyncio.create_task(_runner())
        return ctx

    def list_jobs(
        self,
        status_filter: WorkerStatus | None = None,
        job_type: str | None = None
    ) -> list[TaskContext]:
        jobs = list(self._jobs.values())
        if status_filter:
            jobs = [j for j in jobs if j.status == status_filter]
        if job_type:
            jobs = [j for j in jobs if j.job_type == job_type]
        return jobs

    def get_job(self, job_id: uuid.UUID) -> TaskContext | None:
        return self._jobs.get(job_id)

    def get_active_job_by_target(self, target_uid: uuid.UUID) -> TaskContext | None:
        for job in self._jobs.values():
            if job.target_uid == target_uid and job.status in (WorkerStatus.RUNNING, WorkerStatus.PAUSED):
                return job
        return None

    def pause_job(self, job_id: uuid.UUID) -> bool:
        ctx = self._jobs.get(job_id)
        if ctx and ctx.status == WorkerStatus.RUNNING:
            ctx.pause_event.clear()
            ctx.status = WorkerStatus.PAUSED
            return True
        return False

    def resume_job(self, job_id: uuid.UUID) -> bool:
        ctx = self._jobs.get(job_id)
        if ctx and ctx.status == WorkerStatus.PAUSED:
            ctx.pause_event.set()
            ctx.status = WorkerStatus.RUNNING
            return True
        return False

    def stop_job(self, job_id: uuid.UUID) -> bool:
        ctx = self._jobs.get(job_id)
        if ctx and ctx.task and not ctx.task.done():
            # unpause if paused so cancellation exception propagates
            ctx.pause_event.set()
            ctx.task.cancel()
            return True
        return False


task_manager = TaskManager()
