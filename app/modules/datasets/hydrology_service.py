from decimal import Decimal
import uuid

from app.modules.basins.basin_repository import BasinRepository
from app.modules.projects.project_repository import ProjectRepository
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.evapotranspiration_service import EvapotranspirationService

from app.modules.projects.project_enums import ETSourceEnums

class HydrologyService:
    def __init__(self, project_repository: ProjectRepository, dataset_repository: DatasetRepository, basin_repository: BasinRepository):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.basin_repository = basin_repository

    def evapotranspiration_service(self):
        return EvapotranspirationService(self.dataset_repository, self.basin_repository)

    async def calc_et_actual(self, dataset: uuid.UUID) -> Decimal:
        # Calculate Evapotranspiration Potential

        # Check project et_source 
        if (project.et_source == ETSourceEnums.PENMAN_MONTEITH):
            pet = await self.evapotranspiration_service().calc_pet_penman_monteith(dataset)
        elif (project.et_source == ETSourceEnums.PENMAN_MODIFIKASI):
            pet = await self.evapotranspiration_service().calc_pet_penman_modifikasi(dataset)
        else: 
            raise Exception("Invalid ET Source")

    async def calc_fj_mock(self, dataset: uuid.UUID) -> Decimal:
        # Get Project Data
        project = await self.project_repository.get_project_by_uid(dataset.project_uid)
        if not project:
            raise Exception("Project not found")

        # Get evapotraspiration actual
        if (project.et_source != ETSourceEnums.MANUAL):
            pet = await self.evapotranspiration_service().calc_et_actual(dataset)
        else # Get et from dataset
            pet = 0

        # Get Rainfall / Prepitation
        rainfall = 0

        # Get soil storage and soil moisture capacity
        soil_storage = 0
        smc = 0

        # Calculate Delta Soil Storage
        delta_ss = soil_storage - smc
            
        # Calculate Water Surplus
        water_surplus = rainfall - pet -  delta_ss

    async def calc_nreca(self, dataset: uuid.UUID) -> Decimal:
    
