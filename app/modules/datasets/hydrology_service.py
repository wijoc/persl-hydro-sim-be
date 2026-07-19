from decimal import Decimal
import uuid
import math

from app.modules.projects.schemas.project_data import ProjectStatus, MethodFilter
from app.modules.projects.project_repository import ProjectRepository

from app.modules.basins.basin_repository import BasinRepository

from app.modules.datasets.schemas.dataset_data import InputResolution
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.evapotranspiration_service import EvapotranspirationService


class HydrologyService:
    def __init__(self, project_repository: ProjectRepository, dataset_repository: DatasetRepository, basin_repository: BasinRepository):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.basin_repository = basin_repository

    
    async def run_dependable_flow_calculation(self, project_uid: uuid.UUID):
        # Get project by uid
        project = await self.project_repository.get_by_uid(project_uid)

        # Check project status
        if not project:
            raise Exception("Project not found")

        # Check project status
        if project.status == ProjectStatus.RUNNING:
            raise Exception("Project is already running")
        elif project.status != ProjectStatus.READY:
            raise Exception("Project is not ready to run")

        # Get normalized dataset by dataset uid and project resolution 
        normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(project.dataset_uid, project.simulation_resolution)

        # Check project simulation results
        if project.methods == None:
            raise Exception("Project methods is null")
        
        # Set project status to running
        project = await self.project_repository.update(project_uid, status = ProjectStatus.RUNNING)

        try:
            calculation_results = {}
            for method in project.methods:
                if method == MethodFilter.FJ_MOCK:
                    calculation_results[method] = await self.calc_fj_mock(project, normalized_datasets)
                elif method == MethodFilter.NRECA:
                    calculation_results[method] = await self.calc_nreca(project, normalized_datasets)
            
            # Set project status to completed on success
            await self.project_repository.update(project_uid, status = ProjectStatus.COMPLETED)

            return calculation_results
            
        except Exception as e:
            # Set project status to failed on error
            await self.project_repository.update(project_uid, status = ProjectStatus.FAILED)
            raise e


    async def calc_fj_mock(self, project, normalized_datasets) -> dict:
        # prepare result variable
        fj_mock_results = {}

        # Loop dataset and run water balance calculation
        for index, normalized_dataset in normalized_datasets:
            # get initial soil moisture storage
            if index < 1:
                previous_ss = project['parameters']['initial_soil_moisture']

            # get initial groundwater storage ledger
            previous_gs = 0
            if index < 1:
                previous_gs = project['parameters']['initial_groundwater_storage']

            # set data record for current index 
            start_soil_moisture = previous_ss
            start_groundwater_storage = previous_gs

            # Limited Evapotranspiration (ETa)
            # Formula : 
            # ETa = ETo * (1 - m * (1 - n))
            # where :
            # ETo = Potential evapotranspiration (mm/day)
            # m = Exposed surface factor
            # n = Sun Shine hours
            evapotraspiration_potensial = normalized_datasets['evapotranspiration_in_mm']
            sun_shine_hours = normalized_datasets['sun_shine_hours']
            exposed_surface_factor = project['parameters']['exposed_surface_factor']
            evapotranspiration_actual = evapotraspiration_potensial * (1 - exposed_surface_factor * (1 - sun_shine_hours))
            
            # Water Surplus (WS) and DeltaSS
            # Formula : 
            # WS = P - ETa - deltaSS
            # where : 
            # P = Precipitation (mm/day)
            # ETa = Limited / Actual evapotranspiration (mm/day)
            # deltaSS = Change in soil water storage (mm/day)
            net_input = normalized_dataset['rainfall_in_mm'] - evapotranspiration_actual

            if net_input > 0:
                # Wet Season
                available_ss = project['parameters']['soil_moisture_capacity'] - previous_ss
                if net_input <= available_ss:
                    # Soil absorb everything
                    delta_ss = net_input
                    water_surplus = 0

                    # set current_ss
                    current_ss = previous_ss + net_input
                    
                else:
                    # soil reach saturation
                    delta_ss = available_ss
                    water_surplus = net_input - delta_ss

                    # set current_ss
                    current_ss = project['parameters']['soil_moisture_capacity']

            else: # Dry season
                # calculate Drawdown (d)
                # Formula : 
                # d = (1 - rainday/total_days) * infiltration_coefficitent
                drawdown = (1 - normalized_dataset['raindays']/normalized_dataset['total_days']) * project['parameters']['infiltration_coefficitent']

                # update the current_ss
                current_ss = previous_ss * (1 - drawdown)

                # calculate deltaSS
                delta_ss = current_ss - previous_ss

                # Set water surplus
                water_surplus = 0

            # set nex previous_ss
            previous_ss = current_ss 

            # Infiltration (I)
            # Formula : 
            # I = WS * Infiltration Coefficient
            infiltration = water_surplus * project['parameters']['infiltration_coefficient']

            # Direct Run-off (DRO)
            # Formule : 
            # DRO = WS - I
            direct_runoff = water_surplus - infiltration

            # Groundwater Storage Ledger (GSn)
            # Formula : 
            # GSn = (K * GSn-1) + 0.5 * (1 + K) * Infiltration
            # where : 
            # K = Groundwater recession factor or Runoff coefficient
            # GS_n-1 = Previous groundwater storage
            # Infiltration = Infiltration (mm/day)
            groundwater_storage = (project['parameters']['runoff_coefficient'] * previous_gs) + 0.5 * (1 + project['parameters']['groudwater_storage_coefficient']) * infiltration
            
            # set current gs as previous_gs
            previous_gs = groundwater_storage

            # Base Flow (BF)
            # Formula :
            # BF = 0.5 * (1 + K) * GS_n-1
            # where :
            # K = Groundwater recession factor or Runoff coefficient
            # GS_n-1 = Previous groundwater storage
            base_flow = 0.5 * (1 + project['parameters']['runoff_coefficient']) * groundwater_storage

            # Total Discharge (Q) - River Flow
            # Formula :
            # Q = DRO + BF
            # where :
            # DRO = Direct Run-off
            # BF = Base Flow
            total_discharge = direct_runoff + base_flow

            # Dependable flow (DFQ)
            # Formula : 
            # DFQ = (Q X Basin Area in km2) / 86.4 * D
            # where
            # Q = Total Discharge (m3/s)
            # D = number of days in the period
            dependable_flow = (total_discharge * project['parameters']['basin_area_in_km2']) / (86.4 * normalized_dataset['total_days'])

            # push to list
            if normalized_dataset['date'] not in fj_mock_results:
                fj_mock_results[normalized_dataset['date']] = {}

            fj_mock_results[normalized_dataset['date']][normalized_dataset['period_index']] = {
                'start_soil_moisture': start_soil_moisture,
                'end_soil_moisture': current_ss,
                'start_groundwater_storage': start_groundwater_storage,
                # 'end_groundwater_storage': groundwater_storage,
                'actual_evapotranspiration': evapotranspiration_actual,
                'net_input': net_input,
                'delta_soil_moisture': delta_ss,
                'water_surplus': water_surplus,
                'drawdown': drawdown,
                'infiltration': infiltration,
                'direct_runoff': direct_runoff,
                'groundwater_storage': groundwater_storage,
                'baseflow': base_flow,
                'total_discharge': total_discharge,
                'dependable_flow': dependable_flow
            }
            
        return fj_mock_results


    async def calc_nreca(self, project, normalized_datasets) -> dict:
        # prepare result variable
        nreca_results = {}

        # Get Annual data
        annual_normalized_dataset = await self.dataset_repository.get_annual_normalized_by_dataset_id_and_resolution(project.dataset_uid, 'annual')

        # Loop dataset and run water balance calculation
        for index, normalized_dataset in normalized_datasets:
            # get initial soil moisture storage
            if index < 1:
                previous_ss = project['parameters']['initial_soil_moisture']

            # get initial groundwater storage ledger
            previous_gs = 0
            if index < 1:
                previous_gs = project['parameters']['initial_groundwater_storage']

            # set data record for current index 
            start_soil_moisture = previous_ss
            start_groundwater_storage = previous_gs

            # Calculate NOMINAL
            # Formula : 
            # if SMC == empty : NOMINAL = 100 - (c * Annual Rainfall)
            # where 
            # c = runoff coefficient
            # TODO: Set c as basin parameters
            c = 0.2
            if not project['parameters']['soil_moisture_capacity'] or (project['parameters']['soil_moisture_capacity'] == 0):
                nominal = 100 - (c * annual_normalized_dataset['rainfall_in_mm'])
            else:
                nominal = project['parameters']['soil_moisture_capacity']

            # Calculate Moisture Ratio (MR)
            # Formula :
            # MR = S_t-1 / NOMINAL
            # where : 
            # S_t-1 = previous soil moisture storage
            moisture_ratio = previous_ss / nominal

            # Actual Evapotranspiration AET / ET actual
            # Formula : 
            # Implement KP-01 Wet Boundary : 
            # IF : P - ET Potential >= 0 (Wet Boundary State) :
            # AET / ET Actual = ETo 
            # IF : P - ET Potential < 0 (Dry Boundary State) :
            # AET / ET Actual = P + (ETo - P) * (1 - e^-MR)
            # where :
            # P = Rainfall
            # ETo = ET Potential
            # e = euler's number = approx. 2.71828
            net_input = normalized_dataset['rainfall_in_mm'] - normalized_dataset['evapotranspiration_in_mm']
            if net_input >= 0:
                evapotranspiration_actual = normalized_dataset['evapotranspiration_in_mm']
            else:
                evapotranspiration_actual = normalized_dataset['rainfall_in_mm'] + (normalized_dataset['evapotranspiration_in_mm'] - normalized_dataset['rainfall_in_mm']) * (1 - math.exp(-moisture_ratio))

            # Water Balance
            # Formula : 
            # water_balance = P - AET
            water_balance = normalized_dataset['rainfall_in_mm'] - evapotranspiration_actual
            
            # Excess Moisture Ratio (E)
            # Formula : 
            # E = 0.5 * (1 - tanh(MR - 1 / 0.52))
            excess_moisture_ratio = 0.5 * (1 - math.tanh((moisture_ratio - 1) / 0.52))

            # Water Excess 
            # Formula : 
            # water_excess = E * water_balance
            water_excess = excess_moisture_ratio * water_balance
            
            # Delta Soil Moisture 
            # Formula : 
            # delta_ss = water_excess - water_balance
            delta_soil_moisture = water_excess - water_balance
            current_ss = previous_ss + delta_soil_moisture

            # set current ss as previous_ss
            previous_ss = current_ss

            # Direct Surface Flow (DF)
            # Formula : 
            # DF = water_excess * PSUB
            # where : 
            # PSUB = infiltration coefficient
            direct_surface_flow = water_excess * project['parameters']['infiltration_coefficient']

            # Aquifier Recharge (RECH)
            # Formula :
            # RECH = Water_excess * (1 - PSUB)
            recharge = water_excess * (1 - project['parameters']['infiltration_coefficient'])

            # Accumulated Aquifier Balance / Groundwater Storage (GGWSt)
            # Formula :
            # GWSt = Previous GWS + RECH
            groundwater_storage = previous_gs + recharge

            # Groundwater BaseFlow output (GWF)
            # Formula :
            # GWF = GWF Parameter * GWSt
            # GWF Parameter = baseflow factor
            groundwater_flow = project['parameters']['baseflow_factor'] * groundwater_storage

            # Finalize Aquifer State Storage (GWS_end)
            # Formula : 
            # GWS_end = GWSt - GWF
            groundwater_storage_end = groundwater_storage - groundwater_flow

            # set gws_end gs as previous_gs
            previous_gs = groundwater_storage_end

            # Total Discharge (Q)
            # Formula : 
            # Q = DF + GWF
            total_discharge = direct_surface_flow + groundwater_flow

            # Dependable flow (DFQ)
            # Formula : 
            # DFQ = (Q X Basin Area in km2) / 86.4 * D
            # where
            # Q = Total Discharge (m3/s)
            # D = number of days in the period
            dependable_flow = (total_discharge * project['parameters']['basin_area_in_km2']) / (86.4 * normalized_dataset['total_days'])
            

            if normalized_dataset['date'] not in nreca_results:
                nreca_results[normalized_dataset['date']] = {}

            nreca_results[normalized_dataset['date']][normalized_dataset['period_index']] = {
                'start_soil_moisture': start_soil_moisture,
                'end_soil_moisture': current_ss,
                'start_groundwater_storage': start_groundwater_storage,
                # 'end_groundwater_storage': groundwater_storage_end, // same as field groundwater_storage_end
                'actual_evapotranspiration': evapotranspiration_actual,
                'net_input': net_input,
                'moisture_ratio': moisture_ratio,
                'nominal': nominal,
                'water_balance': water_balance,
                'water_excess': water_excess,
                'excess_moisture_ratio': excess_moisture_ratio,
                'delta_ss': delta_soil_moisture,
                'direct_surface_flow': direct_surface_flow,
                'recharge': recharge,
                'groundwater_storage': groundwater_storage,
                'groundwater_flow': groundwater_flow,
                'groundwater_storage_end': groundwater_storage_end,
                'total_discharge': total_discharge,
                'dependable_flow': dependable_flow,
            }
            