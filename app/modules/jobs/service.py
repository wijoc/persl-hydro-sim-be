import uuid

from fastapi import HTTPException, status

from app.core.task_manager import task_manager, WorkerStatus, JobType, TaskContext
from app.modules.jobs.schemas import JobResponse
from app.modules.projects.project_repository import ProjectRepository
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.datasets.schemas.dataset_data import DatasetStatus, NormalizationMode
from app.core.message_i18n import message
from app.modules.projects.schemas.project_data import ProjectStatus


class JobService:
    def __init__(
        self,
        project_repository: ProjectRepository,
        dataset_repository: DatasetRepository,
        simulation_repository: SimulationRepository,
    ):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.simulation_repository = simulation_repository

    def _to_response(self, ctx: TaskContext) -> JobResponse:
        return JobResponse(
            job_id = ctx.job_id,
            job_type = ctx.job_type,
            target_uid = ctx.target_uid,
            status = ctx.status,
            started_at = ctx.started_at,
            completed_at = ctx.completed_at,
            error = ctx.error
        )

    def list_jobs(
        self,
        status_filter: WorkerStatus | None = None,
        job_type: str | None = None
    ) -> list[JobResponse]:
        # retrieve matching jobs from registry
        jobs = task_manager.list_jobs(status_filter = status_filter, job_type = job_type)
        return [self._to_response(j) for j in jobs]

    def get_job(self, job_id: uuid.UUID) -> JobResponse:
        # retrieve job by id
        ctx = task_manager.get_job(job_id)
        if not ctx:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = f"Job {job_id} not found"
            )
        return self._to_response(ctx)

    def pause_job(self, job_id: uuid.UUID) -> JobResponse:
        # pause active running job
        ctx = task_manager.get_job(job_id)
        if not ctx:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = f"Job {job_id} not found"
            )
        if ctx.status != WorkerStatus.RUNNING:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"Job cannot be paused because current status is '{ctx.status.value}'"
            )
        success = task_manager.pause_job(job_id)
        if not success:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Failed to pause job"
            )
        return self._to_response(ctx)

    def resume_job(self, job_id: uuid.UUID) -> JobResponse:
        # resume paused job
        ctx = task_manager.get_job(job_id)
        if not ctx:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = f"Job {job_id} not found"
            )
        if ctx.status != WorkerStatus.PAUSED:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"Job cannot be resumed because current status is '{ctx.status.value}'"
            )
        success = task_manager.resume_job(job_id)
        if not success:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Failed to resume job"
            )
        return self._to_response(ctx)

    def stop_job(self, job_id: uuid.UUID) -> JobResponse:
        # stop active or paused job
        ctx = task_manager.get_job(job_id)
        if not ctx:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = f"Job {job_id} not found"
            )
        if ctx.status not in (WorkerStatus.RUNNING, WorkerStatus.PAUSED):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"Job cannot be stopped because current status is '{ctx.status.value}'"
            )
        success = task_manager.stop_job(job_id)
        if not success:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Failed to dispatch stop signal to job"
            )
        return self._to_response(ctx)

    async def start_job(self, job_type: JobType, target_uid: uuid.UUID) -> JobResponse:
        # check if job for this target is already active
        active_job = task_manager.get_active_job_by_target(target_uid)
        if active_job:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"A {active_job.job_type} job is already active for this target (status: {active_job.status.value})"
            )

        from app.core.scheduler import run_simulation_job, run_normalization_job

        if job_type == JobType.SIMULATION:
            # validate project exists and is in ready state
            project = await self.project_repository.get_by_uid(target_uid)
            if not project:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = "Project not found"
                )
            if project.get("status") not in (ProjectStatus.READY, ProjectStatus.READY.value):
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = "Project is not ready for simulation"
                )

            ctx = task_manager.spawn(
                job_type = JobType.SIMULATION.value,
                target_uid = target_uid,
                coro_fn = run_simulation_job,
                project_uid = target_uid
            )
            return self._to_response(ctx)

        elif job_type == JobType.NORMALIZATION:
            # validate dataset exists and is in valid state
            dataset = await self.dataset_repository.get_dataset_with_basin_by_uid(target_uid)
            if not dataset:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = "Dataset not found"
                )
            if dataset.status != DatasetStatus.VALID.value and dataset.status != DatasetStatus.VALID:
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = message("datasets.normalize_not_valid").format(status = dataset.status)
                )

            old_status = dataset.status.value if hasattr(dataset.status, "value") else str(dataset.status)
            if not await self.dataset_repository.queue_valid_for_normalization(target_uid):
                # A timeseries write moved it out of valid since the check above
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = message("datasets.normalize_not_valid").format(status = DatasetStatus.DRAFT.value)
                )

            ctx = task_manager.spawn(
                job_type = JobType.NORMALIZATION.value,
                target_uid = target_uid,
                coro_fn = run_normalization_job,
                dataset_uid = target_uid,
                mode = NormalizationMode.MANUAL.value,
                old_status = old_status
            )
            return self._to_response(ctx)

        else:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"Unsupported job type: {job_type}"
            )
