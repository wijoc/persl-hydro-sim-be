import asyncio
import logging
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status

from app.models.simulation import Simulation
from app.modules.simulations.schemas.simulation_data import SimulationStatus
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.simulations.schemas.simulation_create import SimulationCreate

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.schemas.project_data import ProjectStatus

from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.hydrology_service import HydrologyService

logger = logging.getLogger(__name__)


class SimulationService:
    def __init__(
        self, 
        project_repository: ProjectRepository, 
        dataset_repository: DatasetRepository, 
        simulation_repository: SimulationRepository,
        hydrology_service: HydrologyService
    ):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.simulation_repository = simulation_repository
        self.hydrology_service = hydrology_service

    async def _validate_project_and_get_dataset_info(self, project_uid: uuid.UUID) -> tuple[dict, uuid.UUID]:
        # Get project and datasets
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            logger.error(f"[{project_uid}] Project not found")
            raise ValueError("Project not found")

        # Check if project status is ready
        project_status = project.get("status")
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value):
            logger.error(f"[{project_uid}] Project is in invalid state: {project_status}")
            raise ValueError("Project is not ready for simulation")
            
        dataset_uid = project.get("dataset", {}).get("uid") if project.get("dataset") else None
        if not dataset_uid:
            logger.error(f"[{project_uid}] Project does not have a dataset")
            raise ValueError("Project does not have a dataset")
        
        # Get timeseries
        timeseries_list = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
        if not timeseries_list:
            logger.error(f"[{project_uid}] No timeseries found for dataset {dataset_uid}")
            raise ValueError("No timeseries found")
            
        return project, dataset_uid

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
            ctx: Optional TaskContext injected by TaskManager. Provides cooperative
                lifecycle control (pause/resume via asyncio.Event and cancellation
                checkpoints via asyncio.CancelledError).
    """
    async def run_simulation(self, project_uid: uuid.UUID, ctx = None) -> Simulation | None:
        logger.info(f"[{project_uid}] Starting simulation process...")
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        simulations = await self.simulation_repository.select_simulations_by_project_uid(project_uid)
        simulation_uid = None

        if simulations:
            # if one of it's row status is running -> skip
            if any(sim.status == SimulationStatus.RUNNING.value for sim in simulations):
                logger.info(f"[{project_uid}] Simulation is already running, skipping.")
                return None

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
                    else:  # status is not completed
                        logger.info(f"[{project_uid}] Latest simulation status is {latest_sim.status} (not completed), skipping.")
                        return None
            else:
                # Simulation exists but none is completed and none is running
                latest_sim = simulations[0]
                if latest_sim.status in (SimulationStatus.SCHEDULED.value, SimulationStatus.FAILED.value):
                    simulation_uid = latest_sim.uid
                else:
                    logger.info(f"[{project_uid}] Simulation is in state {latest_sim.status}, skipping.")
                    return None
        else:
            # Simulation does not exist yet -> generate new simulation
            logger.info(f"[{project_uid}] No simulation found, generating new simulation...")
            simulation_uid = await self.generate_simulation(project_uid)

        # Set simulation status to running and store simulation data
        simulation = await self.simulation_repository.update(simulation_uid, status = SimulationStatus.RUNNING)
        if not simulation:
            logger.error(f"[{project_uid}] Simulation {simulation_uid} not found to update status")
            return None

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
            
            raise e

    async def trigger_simulation_on_demand(self, project_uid: uuid.UUID, background_tasks) -> bool:
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Project not found")

        project_status = project.get("status")
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value):
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST, 
                detail = "Project is not ready for simulation"
            )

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
            background_tasks.add_task(self.run_simulation, project.uid)
