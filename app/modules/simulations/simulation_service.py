import uuid
from datetime import datetime

from app.models.simulation import Simulation
from app.modules.simulations.schemas.simulation_data import SimulationStatus

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.schemas.project_data import ProjectStatus

from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.simulations.schemas.simulation_create import SimulationCreate

class SimulationService:
    def __init__(self, project_repository: ProjectRepository, dataset_repository: DatasetRepository, simulation_repository: SimulationRepository):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.simulation_repository = simulation_repository

    async def generate_simulation(self, project_uid: uuid.UUID) -> uuid.UUID:
        # Get project and datasets
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise Exception("Project not found")

        # Check if project status is ready, if not throw exception
        project_status = project.get("status")
        if project_status != ProjectStatus.READY and project_status != ProjectStatus.READY.value:
            raise Exception("Project is not ready")
            
        dataset_uid = project.get("dataset", {}).get("uid") if project.get("dataset") else None
        if not dataset_uid:
            raise Exception("Project does not have a dataset")
        
        # Get timeseries
        timeseries_list = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
        if not timeseries_list:
            raise Exception("No timeseries found")


        # Check if simulation is already exists and running
        simulation = await self.simulation_repository.get_simulation_by_project_and_dataset_uid(project_uid, dataset_uid)
        if simulation and simulation.status == SimulationStatus.RUNNING.value:
            raise Exception("Simulation is already running")
        
        # Create simulation with scheduled status
        simulation_data = SimulationCreate(
            project_uid = project_uid,
            dataset_uid = dataset_uid,
            method = project.get("methods", [])
        )
        
        simulation = await self.simulation_repository.create(simulation_data)

        return simulation.uid

    async def run_simulation(self, project_uid: uuid.UUID):
        # Get project and datasets
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise Exception("Project not found")

        # Check if project status is ready, if not throw exception
        project_status = project.get("status")
        if project_status != ProjectStatus.READY and project_status != ProjectStatus.READY.value:
            raise Exception("Project is not ready")
            
        dataset_uid = project.get("dataset", {}).get("uid") if project.get("dataset") else None
        if not dataset_uid:
            raise Exception("Project does not have a dataset")
        
        # Get timeseries
        timeseries_list = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
        if not timeseries_list:
            raise Exception("No timeseries found")


        # Check if simulation is already exists and running
        simulation = await self.simulation_repository.get_simulation_by_project_and_dataset_uid(project_uid, dataset_uid)
        if not simulation:
            raise Exception("Simulation is not yet available, please generate simulation first!")
        elif simulation and simulation.status == SimulationStatus.RUNNING.value:
            raise Exception("Simulation is already running!")
        
        # Set simulation status to running and store simulation data
        simulation = await self.simulation_repository.update_status(simulation.uid, SimulationStatus.RUNNING)
        
