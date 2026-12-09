import asyncio
import logging
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status

from app.core.task_manager import task_manager, WorkerStatus
from app.core.message_i18n import message
from app.core.config import settings

from app.models.simulation import Simulation
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.simulations.schemas.simulation_create import SimulationCreate
from app.modules.simulations.schemas.simulation_data import SimulationStatus, SimulationRunMode, SimulationHistoryStatus, ComparisonMethod
from app.modules.simulations.schemas.simulation_request import SimulationCompareFilter
from app.modules.simulations.schemas.simulation_response import (
    SimulationDischargeResponse,
    DischargeResultResponse,
    FlowDurationResponse,
    MethodDischargeResponse,
)

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.calibration_repository import CalibrationRepository
from app.modules.projects.schemas.project_data import ProjectStatus
from app.modules.projects.schemas.project_responses import ProjectParameters

from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.hydrology_service import HydrologyService
from app.modules.datasets.schemas.dataset_data import DatasetStatus

from app.shared.helpers.hydrology_helper import HydrologyHelper

logger = logging.getLogger(__name__)


class SimulationService:
    def __init__(
        self,
        project_repository: ProjectRepository,
        dataset_repository: DatasetRepository,
        simulation_repository: SimulationRepository,
        hydrology_service: HydrologyService,
        calibration_repository: CalibrationRepository | None = None
    ):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.simulation_repository = simulation_repository
        self.hydrology_service = hydrology_service
        self.calibration_repository = calibration_repository or CalibrationRepository(simulation_repository.db)

    async def _validate_project_and_get_dataset_info(self, project_uid: uuid.UUID) -> tuple[dict, uuid.UUID]:
        # Get project and datasets
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            logger.error(f"[{project_uid}] Project not found")
            raise ValueError("Project not found")

        # Check if project status is ready or running
        project_status = project.get("status")
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value, ProjectStatus.RUNNING, ProjectStatus.RUNNING.value, ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value):
            logger.error(f"[{project_uid}] Project is in invalid state: {project_status}")
            raise ValueError("Project is not ready for simulation")

        dataset = project.get("dataset")
        dataset_uid = dataset.get("uid") if dataset else None
        if not dataset_uid:
            logger.error(f"[{project_uid}] Project does not have a dataset")
            raise ValueError("Project does not have a dataset")

        # Check if dataset status is normalized
        dataset_status = dataset.get("status")
        if dataset_status not in (DatasetStatus.NORMALIZED, DatasetStatus.NORMALIZED.value):
            logger.error(f"[{project_uid}] Dataset {dataset_uid} is not normalized yet (status: {dataset_status})")
            raise ValueError(f"Dataset is not normalized yet (status: {dataset_status})")

        # Check if normalized timeseries exist for the project resolution
        resolution = project.get("resolution")
        normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
            dataset_uid, resolution
        )
        if not normalized_datasets:
            logger.error(f"[{project_uid}] No normalized timeseries found for dataset {dataset_uid} with resolution '{resolution}'")
            raise ValueError(f"No normalized timeseries found for dataset with resolution '{resolution}'")

        # Get timeseries
        timeseries_list = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
        if not timeseries_list:
            logger.error(f"[{project_uid}] No timeseries found for dataset {dataset_uid}")
            raise ValueError("No timeseries found")

        return project, dataset_uid

    async def _log_history(
        self,
        simulation_uid: uuid.UUID,
        mode: str,
        old_status: str,
        process_status: SimulationHistoryStatus,
        started_at: datetime | None,
        comment: str | None = None
    ) -> None:
        await self.simulation_repository.insert_history(
            simulation_uid = simulation_uid,
            mode = mode,
            old_status = old_status,
            process_status = process_status.value,
            system_version = settings.SYSTEM_VERSION,
            started_at = started_at,
            comment = comment
        )

    async def generate_simulation(self, project_uid: uuid.UUID) -> uuid.UUID:
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        # Check if simulation is already exists and running
        simulation = await self.simulation_repository.get_simulation_by_project_and_dataset_uid(project_uid, dataset_uid)
        if simulation and simulation.status == SimulationStatus.RUNNING.value:
            raise ValueError("Simulation is already running")

        # Create simulation with scheduled status
        utc_now = datetime.now(timezone.utc).strftime("%Y%m%d")
        simulation_data = SimulationCreate(
            project_uid = project_uid,
            dataset_uid = dataset_uid,
            name = f"Simulation - {project.get('name', 'Baseline')} - {utc_now}",
            methods = project.get("methods", [])
        )

        simulation = await self.simulation_repository.create(simulation_data)

        return simulation.uid

    """ Run simulation pipeline for a project.
        Args:
            mode: automatic (scheduler) or manual (on demand), recorded in the simulation history.
            ctx: Optional TaskContext injected by TaskManager. Provides cooperative
                lifecycle control (pause/resume via asyncio.Event and cancellation
                checkpoints via asyncio.CancelledError).
    """
    async def run_simulation(self, project_uid: uuid.UUID, mode: str = SimulationRunMode.MANUAL.value, ctx = None) -> Simulation | None:
        logger.info(f"[{project_uid}] Starting simulation process...")
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        simulations = await self.simulation_repository.select_simulations_by_project_uid(project_uid)
        simulation_uid = None
        old_status = SimulationStatus.SCHEDULED.value

        if simulations:
            # if one of it's row status is running -> check if actively running in TaskManager
            running_sims = [sim for sim in simulations if sim.status == SimulationStatus.RUNNING.value]
            if running_sims:
                active_job = task_manager.get_active_job_by_target(project_uid)
                if active_job and active_job.status in (WorkerStatus.RUNNING, WorkerStatus.PAUSED):
                    logger.info(f"[{project_uid}] Simulation is already running, skipping.")
                    return None
                # Stale running state from previous process failure, mark as failed to recover
                logger.info(f"[{project_uid}] Stale running simulation found without active worker, recovering.")
                for sim in running_sims:
                    await self.simulation_repository.update(
                        sim.uid,
                        status = SimulationStatus.FAILED,
                        error = "Previous run was interrupted"
                    )
                    await self._log_history(
                        sim.uid, mode, SimulationStatus.RUNNING.value, SimulationHistoryStatus.INTERRUPTED,
                        started_at = sim.started_at, comment = "Previous run was interrupted"
                    )
                # Re-fetch simulations after recovery
                simulations = await self.simulation_repository.select_simulations_by_project_uid(project_uid)

            # if one of it's row status is completed
            if any(sim.status == SimulationStatus.COMPLETED.value for sim in simulations):
                if len(simulations) > 3:
                    logger.info(f"[{project_uid}] Project already has > 3 simulations ({len(simulations)}), skipping.")
                    return None
                else:  # simulation <= 3
                    latest_sim = simulations[0]
                    if latest_sim.status == SimulationStatus.COMPLETED.value:
                        logger.info(f"[{project_uid}] Latest simulation completed, generating new simulation...")
                        simulation_uid = await self.generate_simulation(project_uid)
                    elif latest_sim.status in (SimulationStatus.SCHEDULED.value, SimulationStatus.FAILED.value):
                        logger.info(f"[{project_uid}] Re-running {latest_sim.status} simulation {latest_sim.uid}...")
                        simulation_uid = latest_sim.uid
                        old_status = latest_sim.status
                    else:  # status is not completed
                        logger.info(f"[{project_uid}] Latest simulation status is {latest_sim.status} (not completed), skipping.")
                        return None
            else:
                # Simulation exists but none is completed and none is running
                latest_sim = simulations[0]
                if latest_sim.status in (SimulationStatus.SCHEDULED.value, SimulationStatus.FAILED.value):
                    simulation_uid = latest_sim.uid
                    old_status = latest_sim.status
                else:
                    logger.info(f"[{project_uid}] Simulation is in state {latest_sim.status}, skipping.")
                    return None
        else:
            # Simulation does not exist yet -> generate new simulation
            logger.info(f"[{project_uid}] No simulation found, generating new simulation...")
            simulation_uid = await self.generate_simulation(project_uid)

        # Set simulation status to running and store simulation data
        started_at = datetime.now(timezone.utc)
        simulation = await self.simulation_repository.update(
            simulation_uid,
            status = SimulationStatus.RUNNING,
            started_at = started_at,
            completed_at = None,
            system_version = settings.SYSTEM_VERSION
        )
        if not simulation:
            logger.error(f"[{project_uid}] Simulation {simulation_uid} not found to update status")
            return None

        # Set project status to running
        await self.project_repository.update(project_uid, status = ProjectStatus.RUNNING.value)

        try:
            # Checkpoint: yield to event loop, wait if paused, or raise CancelledError if stopped
            if ctx:
                await ctx.checkpoint()

            # Call Hydrology service to run calculation
            calculation_results = await self.hydrology_service.run_dependable_flow_calculation(project.get("uid"))

            # Checkpoint: check pause/cancel status before persisting large calculation results
            if ctx:
                await ctx.checkpoint()

            # Fetch normalized datasets again to get rainfall, evapotranspiration, and rainy days
            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                project.get("dataset", {}).get("uid"), project.get("resolution")
            )

            # Store the results
            await self.simulation_repository.store_calculation_results(
                simulation_uid = simulation.uid,
                project_uid = project.get("uid"),
                parameters = project.get("parameters", {}),
                normalized_datasets = normalized_datasets,
                calculation_results = calculation_results
            )

            # Checkpoint: check pause/cancel status before metrics calculation
            if ctx:
                await ctx.checkpoint()

            # Calculate simulation regression metrics
            metric_results = await self.hydrology_service.calc_regression_metric(
                simulation = simulation,
                in_memory_results = calculation_results
            )

            # Checkpoint: check pause/cancel status before finalizing simulation
            if ctx:
                await ctx.checkpoint()

            # Store the calculation metrics
            await self.simulation_repository.store_simulation_metrics(
                simulation_uid = simulation.uid,
                metrics = metric_results
            )

            # Set simulation status to completed
            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.COMPLETED,
                completed_at = datetime.now(timezone.utc),
                error = None
            )

            await self._log_history(simulation.uid, mode, old_status, SimulationHistoryStatus.COMPLETED, started_at)

            # Set project status to completed
            await self.project_repository.update(
                project_uid,
                status = ProjectStatus.COMPLETED.value
            )

            logger.info(f"[{project_uid}] Successfully completed simulation {simulation.uid}.")

            return simulation
        except asyncio.CancelledError:
            # Handle worker stop/cancellation requested through TaskManager
            logger.info(f"[{project_uid}] Simulation was stopped/cancelled by user.")
            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.FAILED,
                completed_at = datetime.now(timezone.utc),
                error = "Simulation stopped by user"
            )
            await self._log_history(
                simulation.uid, mode, old_status, SimulationHistoryStatus.CANCELLED, started_at, "Simulation stopped by user"
            )
            await self.project_repository.update(
                project_uid,
                status = ProjectStatus.FAILED.value
            )

            raise
        except Exception as e:
            error_message = str(e)
            logger.error(f"[{project_uid}] Error during simulation {simulation.uid}: {error_message}")

            # Set simulation status to failed and store the error message
            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.FAILED,
                completed_at = datetime.now(timezone.utc),
                error = error_message
            )
            await self._log_history(simulation.uid, mode, old_status, SimulationHistoryStatus.FAILED, started_at, error_message)
            await self.project_repository.update(
                project_uid,
                status = ProjectStatus.FAILED.value
            )

            raise e

    async def trigger_simulation_on_demand(self, project_uid: uuid.UUID, background_tasks) -> bool:
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Project not found")

        project_status = project.get("status")
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value, ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Project is not ready for simulation"
            )
        if project_status in (ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value):
            await self.project_repository.update(project_uid, status = ProjectStatus.READY.value)

        dataset_uid = project.get("dataset", {}).get("uid") if project.get("dataset") else None
        if not dataset_uid:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Project does not have a dataset"
            )

        simulations = await self.simulation_repository.select_simulations_by_project_uid(project_uid)
        if simulations:
            if any(sim.status == SimulationStatus.RUNNING.value for sim in simulations):
                raise HTTPException(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    detail = "Simulation is already running for this project"
                )
            if any(sim.status == SimulationStatus.COMPLETED.value for sim in simulations):
                if len(simulations) > 3:
                    raise HTTPException(
                        status_code = status.HTTP_400_BAD_REQUEST,
                        detail = "Project has reached maximum limit of simulations"
                    )
                latest_sim = simulations[0]
                if latest_sim.status != SimulationStatus.COMPLETED.value:
                    raise HTTPException(
                        status_code = status.HTTP_400_BAD_REQUEST,
                        detail = f"Latest simulation is not completed (status: {latest_sim.status})"
                    )

        try:
            # Spawn job via TaskManager so it is registered for monitoring, pause, resume, and stop
            from app.core.scheduler import run_simulation_job
            from app.core.task_manager import task_manager
            task_manager.spawn("simulation", project_uid, run_simulation_job, project_uid)
        except Exception:
            # Fallback to standard BackgroundTasks if TaskManager is not available
            background_tasks.add_task(self.run_simulation, project_uid)
        return True

    async def process_automatic_simulations(self, background_tasks) -> None:
        projects = await self.project_repository.select_projects_by_status(ProjectStatus.READY.value)
        if not projects:
            return

        for project in projects:
            # Check if project's dataset is normalized before queuing
            project_detail = await self.project_repository.get_by_uid(project.uid)
            if not project_detail:
                continue

            dataset_info = project_detail.get("dataset")
            if not dataset_info or dataset_info.get("status") not in (DatasetStatus.NORMALIZED, DatasetStatus.NORMALIZED.value):
                continue

            # Check if normalized data exists for the project's resolution
            resolution = project_detail.get("resolution")
            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                dataset_info.get("uid"), resolution
            )
            if not normalized_datasets:
                continue

            # Check existing simulations for this project
            simulations = await self.simulation_repository.select_simulations_by_project_uid(project.uid)
            if simulations:
                # If simulation is already running or completed, skip automatic run
                if any(sim.status in (SimulationStatus.RUNNING.value, SimulationStatus.COMPLETED.value) for sim in simulations):
                    continue
                # No simulation is completed and none is running; only auto-run if scheduled
                if simulations[0].status != SimulationStatus.SCHEDULED.value:
                    continue

            background_tasks.add_task(self.run_simulation, project.uid, mode = SimulationRunMode.AUTOMATIC.value)

    """ Run simulation pipeline for a calibration, a calibration only owns 1 simulation.
        Calibration status follows project status: ready -> running -> completed / failed.
        Args:
            mode: automatic (scheduler) or manual (on demand), recorded in the simulation history.
            ctx: Optional TaskContext injected by TaskManager (pause/resume/cancel checkpoints).
    """
    async def run_calibration_simulation(self, calibration_uid: uuid.UUID, mode: str = SimulationRunMode.MANUAL.value, ctx = None) -> Simulation | None:
        logger.info(f"[calibration:{calibration_uid}] Starting calibration simulation process...")
        calibration = await self.calibration_repository.get_by_uid(calibration_uid)
        if not calibration:
            logger.error(f"[calibration:{calibration_uid}] Calibration not found")
            raise ValueError("Calibration not found")

        project_uid = calibration.project_uid
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        simulation = await self.simulation_repository.get_simulation_by_calibration_uid(calibration_uid)
        if simulation:
            if simulation.status == SimulationStatus.COMPLETED.value:
                # Already has its simulation, only sync calibration status
                logger.info(f"[calibration:{calibration_uid}] Simulation already completed, skipping.")
                await self.calibration_repository.update(calibration_uid, status = ProjectStatus.COMPLETED.value)
                return None

            if simulation.status == SimulationStatus.RUNNING.value:
                active_job = task_manager.get_active_job_by_target(calibration_uid)
                if active_job and active_job.status in (WorkerStatus.RUNNING, WorkerStatus.PAUSED) and active_job is not ctx:
                    logger.info(f"[calibration:{calibration_uid}] Simulation is already running, skipping.")
                    return None
                # Stale running state from previous process failure, re-run the same simulation
                logger.info(f"[calibration:{calibration_uid}] Stale running simulation found without active worker, recovering.")
                await self._log_history(
                    simulation.uid, mode, SimulationStatus.RUNNING.value, SimulationHistoryStatus.INTERRUPTED,
                    started_at = simulation.started_at, comment = "Previous run was interrupted"
                )

            # Scheduled, failed or stale running -> re-run the same simulation
            logger.info(f"[calibration:{calibration_uid}] Re-running {simulation.status} simulation {simulation.uid}...")
        else:
            utc_now = datetime.now(timezone.utc).strftime("%Y%m%d")
            simulation = await self.simulation_repository.create(SimulationCreate(
                project_uid = project_uid,
                calibration_uid = calibration_uid,
                dataset_uid = dataset_uid,
                name = f"Simulation - {calibration.name} - {utc_now}",
                methods = project.get("methods", [])
            ))

        # Set simulation and calibration status to running
        old_status = simulation.status
        started_at = datetime.now(timezone.utc)
        simulation = await self.simulation_repository.update(
            simulation.uid,
            status = SimulationStatus.RUNNING,
            started_at = started_at,
            completed_at = None,
            error = None,
            system_version = settings.SYSTEM_VERSION
        )
        await self.calibration_repository.update(calibration_uid, status = ProjectStatus.RUNNING.value)

        try:
            if ctx:
                await ctx.checkpoint()

            # Run calculation with calibrated parameters
            calculation_results = await self.hydrology_service.run_dependable_flow_calculation(
                project_uid,
                parameter_change = calibration.parameter_change
            )

            if ctx:
                await ctx.checkpoint()

            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                dataset_uid, project.get("resolution")
            )

            calibrated_project = HydrologyHelper.apply_parameter_change(project, calibration.parameter_change)
            await self.simulation_repository.store_calculation_results(
                simulation_uid = simulation.uid,
                project_uid = project_uid,
                parameters = calibrated_project.get("parameters", {}),
                normalized_datasets = normalized_datasets,
                calculation_results = calculation_results
            )

            if ctx:
                await ctx.checkpoint()

            metric_results = await self.hydrology_service.calc_regression_metric(
                simulation = simulation,
                in_memory_results = calculation_results
            )

            if ctx:
                await ctx.checkpoint()

            await self.simulation_repository.store_simulation_metrics(
                simulation_uid = simulation.uid,
                metrics = metric_results
            )

            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.COMPLETED,
                completed_at = datetime.now(timezone.utc),
                error = None
            )
            await self._log_history(simulation.uid, mode, old_status, SimulationHistoryStatus.COMPLETED, started_at)
            await self.calibration_repository.update(calibration_uid, status = ProjectStatus.COMPLETED.value)

            logger.info(f"[calibration:{calibration_uid}] Successfully completed simulation {simulation.uid}.")

            return simulation
        except asyncio.CancelledError:
            logger.info(f"[calibration:{calibration_uid}] Simulation was stopped/cancelled by user.")
            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.FAILED,
                completed_at = datetime.now(timezone.utc),
                error = "Simulation stopped by user"
            )
            await self._log_history(
                simulation.uid, mode, old_status, SimulationHistoryStatus.CANCELLED, started_at, "Simulation stopped by user"
            )
            await self.calibration_repository.update(calibration_uid, status = ProjectStatus.FAILED.value)

            raise
        except Exception as e:
            error_message = str(e)
            logger.error(f"[calibration:{calibration_uid}] Error during simulation {simulation.uid}: {error_message}")

            await self.simulation_repository.update(
                simulation.uid,
                status = SimulationStatus.FAILED,
                completed_at = datetime.now(timezone.utc),
                error = error_message
            )
            await self._log_history(simulation.uid, mode, old_status, SimulationHistoryStatus.FAILED, started_at, error_message)
            await self.calibration_repository.update(calibration_uid, status = ProjectStatus.FAILED.value)

            raise e

    async def trigger_calibration_simulation_on_demand(self, project_uid: uuid.UUID, calibration_uid: uuid.UUID, background_tasks) -> bool:
        calibration = await self.calibration_repository.get_by_uid(calibration_uid)
        if not calibration or calibration.project_uid != project_uid:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Calibration not found")

        # 1 calibration only owns 1 simulation, completed calibration can not be re-run
        if calibration.status in (ProjectStatus.RUNNING, ProjectStatus.RUNNING.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Simulation is already running for this calibration"
            )
        if calibration.status in (ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Calibration already has a completed simulation"
            )
        if calibration.status not in (ProjectStatus.READY, ProjectStatus.READY.value, ProjectStatus.FAILED, ProjectStatus.FAILED.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Calibration is not ready for simulation"
            )

        try:
            await self._validate_project_and_get_dataset_info(project_uid)
        except ValueError as e:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = str(e))

        simulation = await self.simulation_repository.get_simulation_by_calibration_uid(calibration_uid)
        if simulation and simulation.status == SimulationStatus.RUNNING.value and task_manager.get_active_job_by_target(calibration_uid):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = "Simulation is already running for this calibration"
            )

        if calibration.status in (ProjectStatus.FAILED, ProjectStatus.FAILED.value):
            await self.calibration_repository.update(calibration_uid, status = ProjectStatus.READY.value)

        try:
            # Spawn job via TaskManager so it is registered for monitoring, pause, resume, and stop
            from app.core.scheduler import run_calibration_simulation_job
            task_manager.spawn("simulation", calibration_uid, run_calibration_simulation_job, calibration_uid)
        except Exception:
            # Fallback to standard BackgroundTasks if TaskManager is not available
            background_tasks.add_task(self.run_calibration_simulation, calibration_uid)
        return True

    async def process_automatic_calibration_simulations(self, background_tasks) -> None:
        calibrations = await self.calibration_repository.select_calibrations_by_status(ProjectStatus.READY.value)
        if not calibrations:
            return

        for calibration in calibrations:
            # Project and its dataset must be runnable, otherwise keep calibration ready for the next poll
            try:
                await self._validate_project_and_get_dataset_info(calibration.project_uid)
            except ValueError:
                continue

            # 1 calibration only owns 1 simulation, skip if it is already running or completed
            simulation = await self.simulation_repository.get_simulation_by_calibration_uid(calibration.uid)
            if simulation and simulation.status in (SimulationStatus.RUNNING.value, SimulationStatus.COMPLETED.value):
                if simulation.status == SimulationStatus.COMPLETED.value:
                    await self.calibration_repository.update(calibration.uid, status = ProjectStatus.COMPLETED.value)
                continue

            background_tasks.add_task(self.run_calibration_simulation, calibration.uid, mode = SimulationRunMode.AUTOMATIC.value)

    async def get_simulation_discharges(self, simulation_uid: uuid.UUID) -> SimulationDischargeResponse:
        context = await self.simulation_repository.get_discharge_context_by_simulation_uid(simulation_uid)
        if not context:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("simulations.not_found", default = "Simulation not found.")
            )

        return await self._build_discharge_response(context)

    async def get_project_discharges(self, project_uid: uuid.UUID) -> SimulationDischargeResponse:
        # Metrics are already served by GET /projects/{uid}/metrics
        return await self._build_discharge_response(await self._get_baseline_context(project_uid), include_metrics = False, include_parameters = False)

    async def get_calibration_discharges(self, project_uid: uuid.UUID, calibration_uid: uuid.UUID) -> SimulationDischargeResponse:
        await self._get_project(project_uid)

        # Calibration must belong to the given project
        calibration = await self.calibration_repository.get_by_uid(calibration_uid)
        if not calibration or calibration.project_uid != project_uid:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.calibration.not_found", default = "Calibration not found.")
            )

        if calibration.status not in (ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("projects.calibration.not_completed", default = "Calibration simulation is not completed yet.")
            )

        context = await self.simulation_repository.get_calibration_discharge_context(project_uid, calibration_uid)
        if not context:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("simulations.no_calibration", default = "Calibration has no completed simulation for this project.")
            )

        # Same shape as GET /projects/{uid}/simulation, metrics are excluded by the router
        return await self._build_discharge_response(context, include_metrics = False)

    async def get_simulation_comparison(self, filters: SimulationCompareFilter) -> list[SimulationDischargeResponse]:
        # Single simulation comparison -> compare 2 method in 1 project
        if filters.comparison_method == ComparisonMethod.BETWEEN_METHOD:
            return await self._get_method_comparison(filters.project_uid)

        # Multiple projects comparison -> compare latest baseline simulation of each project
        if filters.comparison_method == ComparisonMethod.BETWEEN_PROJECTS:
            contexts = await self._get_projects_comparison(list(dict.fromkeys(filters.project_uids)))

        # Project to it's calibration comparison -> compare latest baseline simulation with selected calibration's latest simulation
        elif filters.comparison_method == ComparisonMethod.BETWEEN_PROJECT_CALIBRATION:
            baseline = await self._get_baseline_context(filters.project_uid)
            calibration = await self.simulation_repository.get_calibration_discharge_context(filters.project_uid, filters.calibration_uid)
            if not calibration:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = message("simulations.no_calibration", default = "Calibration has no completed simulation for this project.")
                )
            contexts = [baseline, calibration]

        # Default -> compare between simulation, simulation_uids will be required here
        else:
            contexts = await self._get_completed_contexts(filters.simulation_uids)

        # Rows are aligned by period on the client, mixing biweekly and monthly makes them incomparable
        if len({context.resolution for context in contexts}) > 1:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.resolution_mismatch", default = "Simulations with different resolutions cannot be compared.")
            )

        return [await self._build_discharge_response(context) for context in contexts]

    async def _get_method_comparison(self, project_uid: uuid.UUID) -> list[SimulationDischargeResponse]:
        # Latest completed baseline simulation for each project method
        project = await self._get_project(project_uid)

        methods = self._valid_methods(project.get("methods"))
        self._ensure_multiple_methods(methods)

        responses = []
        for method in methods:
            context = await self.simulation_repository.get_baseline_discharge_context_by_method(project_uid, method)
            if not context:
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND,
                    detail = f"{message('simulations.no_method_simulation', default = 'Project has no completed simulation for method')} {method}"
                )
            responses.append(await self._build_discharge_response(context, only_methods = [method], display_name = method))

        return responses

    @staticmethod
    def _valid_methods(methods: list[str] | None) -> list[str]:
        from app.modules.projects.schemas.project_data import MethodFilter

        valid = (MethodFilter.NRECA.value, MethodFilter.FJ_MOCK.value)
        return list(dict.fromkeys(m for m in (methods or []) if m in valid))

    @staticmethod
    def _ensure_multiple_methods(methods: list[str]) -> None:
        if len(methods) < 2:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.single_method", default = "Project only has 1 method, nothing to compare.")
            )

    async def _get_projects_comparison(self, project_uids: list[uuid.UUID]) -> list:
        projects = [await self._get_project(project_uid) for project_uid in project_uids]

        # Only projects on the same basin are comparable (datasets may differ), a single project is returned as it is
        if len({project.get("basin_uid") for project in projects}) > 1:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.project_basin_mismatch", default = "Compared projects must use the same basin.")
            )

        return [await self._get_project_baseline_context(project_uid) for project_uid in project_uids]

    async def _get_project(self, project_uid: uuid.UUID) -> dict:
        project = await self.project_repository.get_by_uid(project_uid)

        if not project:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("projects.not_found")
            )

        return project

    async def _get_baseline_context(self, project_uid: uuid.UUID):
        await self._get_project(project_uid)
        return await self._get_project_baseline_context(project_uid)

    async def _get_project_baseline_context(self, project_uid: uuid.UUID):
        """ Get only latest baseline of given project """
        context = await self.simulation_repository.get_baseline_discharge_context(project_uid)

        if not context:
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("simulations.no_baseline", default = "Project has no completed baseline simulation yet.")
            )

        return context

    async def _get_completed_contexts(self, simulation_uids: list[uuid.UUID]) -> list:
        simulation_uids = list(dict.fromkeys(simulation_uids))
        contexts = await self.simulation_repository.select_discharge_contexts_by_simulation_uids(simulation_uids)
        contexts_map = {context.Simulation.uid: context for context in contexts}

        if len(contexts_map) != len(simulation_uids):
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND,
                detail = message("simulations.not_found", default = "Simulation not found.")
            )

        if any(context.Simulation.status != SimulationStatus.COMPLETED.value for context in contexts):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.not_completed", default = "Only completed simulations can be compared.")
            )

        # Check if using the same basin and dataset
        if len({context.basin_uid for context in contexts}) > 1:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.basin_mismatch", default = "Compared simulations must use the same basin.")
            )

        if len({context.Simulation.dataset_uid for context in contexts}) > 1:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = message("simulations.dataset_mismatch", default = "Compared simulations must use the same dataset.")
            )

        # Keep the order requested by the client
        return [contexts_map[uid] for uid in simulation_uids]

    async def _build_discharge_response(
        self,
        context,
        only_methods: list[str] | None = None,
        display_name: str | None = None,
        include_metrics: bool = True,
        include_parameters: bool = True
    ) -> SimulationDischargeResponse:
        from app.modules.projects.schemas.project_data import MethodFilter

        simulation, resolution = context.Simulation, context.resolution

        methods = self._valid_methods(simulation.methods)
        if only_methods is not None:
            methods = [m for m in methods if m in only_methods]
        rows = await self.simulation_repository.select_discharges_by_simulation_uid(simulation.uid)

        results = []
        for sim_result, nreca, fj_mock in rows:
            method_values = {}
            if MethodFilter.NRECA.value in methods:
                method_values[MethodFilter.NRECA.value] = (
                    MethodDischargeResponse.model_validate(nreca) if nreca else MethodDischargeResponse()
                )
            if MethodFilter.FJ_MOCK.value in methods:
                method_values[MethodFilter.FJ_MOCK.value] = (
                    MethodDischargeResponse.model_validate(fj_mock) if fj_mock else MethodDischargeResponse()
                )

            results.append(DischargeResultResponse(
                date = sim_result.result_date,
                period_index = sim_result.period_index,
                label = self._period_label(sim_result.result_date, sim_result.period_index, resolution),
                rainy_days = sim_result.rainy_days,
                rainfall_in_mm = sim_result.rainfall_in_mm,
                evapotranspiration_in_mm = sim_result.evapotranspiration_in_mm,
                observed_discharge = sim_result.observed_discharge_q,
                methods = method_values
            ))

        # Flow duration curve over the whole record, from the rows already loaded, see docs/fdc_request_cost.md
        fdc = {
            method: FlowDurationResponse(**self.hydrology_service.calc_flow_duration(
                [result.methods[method].total_run_off for result in results]
            ))
            for method in methods
        }

        return SimulationDischargeResponse(
            simulation_uid = simulation.uid,
            simulation_name = simulation.name,
            display_name = display_name or context.display_name,
            status = simulation.status,
            project_uid = simulation.project_uid,
            calibration_uid = simulation.calibration_uid,
            resolution = resolution,
            methods = methods,
            results = results,
            fdc = fdc,
            metrics = await self._build_metrics(simulation, methods) if include_metrics else {},
            parameters = await self._build_parameters(simulation) if include_parameters else None
        )

    async def _build_parameters(self, simulation: Simulation) -> ProjectParameters | None:
        """ Baseline / scenario simulation use project parameters, calibration simulation override them with its parameter_change """
        project = await self.project_repository.get_by_uid(simulation.project_uid)
        if not project:
            return None

        if simulation.calibration_uid:
            calibration = await self.calibration_repository.get_by_uid(simulation.calibration_uid)
            if calibration:
                project = HydrologyHelper.apply_parameter_change(project, calibration.parameter_change)

        return ProjectParameters.model_validate(project.get("parameters") or {})

    async def _build_metrics(self, simulation: Simulation, methods: list[str]) -> dict:
        """ Same shape as GET /projects/{uid}/metrics, scoped to a single simulation """
        rows = await self.simulation_repository.select_metrics_by_simulation_uid(simulation.uid)
        date_str = simulation.created_at.strftime("%Y-%m-%d") if simulation.created_at else None

        metrics = {}
        for row in rows:
            if row.method not in methods:
                continue

            base_item = {
                "simulation_uid": simulation.uid,
                "simulation_name": simulation.name,
                "method": row.method,
                "date": date_str,
            }

            metrics[row.method] = {
                "nse": [{**base_item, "value": row.nse}],
                "rmse": [{**base_item, "value": row.rmse}],
                "pbias": [{**base_item, "value": row.pbias}],
                "coefficient_of_determination": [{**base_item, "value": row.coefficient_of_determination}],
            }

        return metrics

    @staticmethod
    def _period_label(date: datetime, period_index: int, resolution: str) -> str:
        month_label = date.strftime("%b")
        if resolution == "monthly":
            return month_label
        return f"{month_label} W{period_index}"
