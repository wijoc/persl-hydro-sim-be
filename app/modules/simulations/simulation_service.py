import uuid
from datetime import datetime

from app.models.simulation import Simulation
from app.modules.simulations.schemas.simulation_data import SimulationStatus
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.simulations.schemas.simulation_create import SimulationCreate

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.schemas.project_data import ProjectStatus

from app.modules.datasets.dataset_repository import DatasetRepository

from app.modules.datasets.hydrology_service import HydrologyService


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

    async def _validate_project_and_get_dataset_info(self, project_uid: uuid.UUID) -> uuid.UUID:
        # Get project and datasets
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise ValueError("Project not found")

        # Check if project status is ready
        project_status = project.get("status")
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value):
            raise ValueError("Project is not ready")
            
        dataset_uid = project.get("dataset", {}).get("uid") if project.get("dataset") else None
        if not dataset_uid:
            raise ValueError("Project does not have a dataset")
        
        # Get timeseries
        timeseries_list = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
        if not timeseries_list:
            raise ValueError("No timeseries found")
            
        return project, dataset_uid

    async def generate_simulation(self, project_uid: uuid.UUID) -> uuid.UUID:
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        # Check if simulation is already exists and running
        simulation = await self.simulation_repository.get_simulation_by_project_and_dataset_uid(project_uid, dataset_uid)
        if simulation and simulation.status == SimulationStatus.RUNNING.value:
            raise ValueError("Simulation is already running")
        
        # Create simulation with scheduled status
        simulation_data = SimulationCreate(
            project_uid = project_uid,
            dataset_uid = dataset_uid,
            method = project.get("methods", [])
        )
        
        simulation = await self.simulation_repository.create(simulation_data)

        return simulation.uid

    async def run_simulation(self, project_uid: uuid.UUID):
        project, dataset_uid = await self._validate_project_and_get_dataset_info(project_uid)

        # Check if simulation is already exists and running
        simulation = await self.simulation_repository.get_simulation_by_project_and_dataset_uid(project_uid, dataset_uid)
        if not simulation:
            raise ValueError("Simulation is not yet available, please generate simulation first!")
        elif simulation.status == SimulationStatus.RUNNING.value:
            raise ValueError("Simulation is already running!")
        
        # Set simulation status to running and store simulation data
        simulation = await self.simulation_repository.update(simulation.uid, status=SimulationStatus.RUNNING)

        try:
            # Call Hydrology service to run calculation
            calculation_results = await self.hydrology_service.run_dependable_flow_calculation(project.get("uid"))
            
            # Fetch normalized datasets again to get rainfall, evapotranspiration, and rainy days
            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                project.get("dataset", {}).get("uid"), project.get("resolution")
            )

            # Store the results
            await self.simulation_repository.store_calculation_results(
                simulation_uid=simulation.uid,
                project_uid=project.get("uid"),
                parameters=project.get("parameters", {}),
                normalized_datasets=normalized_datasets,
                calculation_results=calculation_results
            )
            
            # Set simulation status to completed
            await self.simulation_repository.update(simulation.uid, status=SimulationStatus.COMPLETED)
        except Exception as e:
            # Set simulation status to failed and store the error message
            await self.simulation_repository.update(simulation.uid, status=SimulationStatus.FAILED, error=str(e))
            raise e

        
        
