from decimal import Decimal
import uuid
import math
import numpy as np

from app.modules.projects.schemas.project_data import ProjectStatus, MethodFilter
from app.modules.projects.project_repository import ProjectRepository

from app.modules.basins.basin_repository import BasinRepository

from app.modules.datasets.schemas.dataset_data import InputResolution
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.evapotranspiration_service import EvapotranspirationService
from app.modules.simulations.simulation_repository import SimulationRepository


""" 
Hydrolocy Service Class
All hydrological calculations related to flow calculation and/or water discharge should be done in this class

Personal Note : 
- Use `triple-"` for method description and `#` for psudeo-code
- Use underscore_snake_case for variable and method naming convention that visibility is private
"""
class HydrologyService:
    def __init__(
        self,
        project_repository: ProjectRepository,
        dataset_repository: DatasetRepository,
        basin_repository: BasinRepository,
        simulation_repository: SimulationRepository | None = None
    ):
        self.project_repository = project_repository
        self.dataset_repository = dataset_repository
        self.basin_repository = basin_repository
        self.simulation_repository = simulation_repository or SimulationRepository(dataset_repository.db)
    
    async def run_dependable_flow_calculation(self, project_uid: uuid.UUID):
        # Get project by uid
        project = await self.project_repository.get_by_uid(project_uid)

        # Check project status
        if not project:
            raise Exception("Project not found")

        project_status = project.get("status") if isinstance(project, dict) else project.status
        if project_status not in (ProjectStatus.READY, ProjectStatus.READY.value, ProjectStatus.RUNNING, ProjectStatus.RUNNING.value):
            raise Exception("Project is not ready to run")

        dataset_uid = project.get("dataset", {}).get("uid") if isinstance(project, dict) and project.get("dataset") else getattr(project, "dataset_uid", None)
        resolution = project.get("resolution") if isinstance(project, dict) else getattr(project, "simulation_resolution", None)

        # Get normalized dataset by dataset uid and project resolution 
        normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(dataset_uid, resolution)
        if not normalized_datasets:
            raise Exception(f"No normalized dataset found for dataset {dataset_uid} with resolution '{resolution}'. Please ensure dataset normalization has completed.")

        methods = project.get("methods") if isinstance(project, dict) else getattr(project, "methods", None)
        # Check project simulation results
        if methods is None:
            raise Exception("Project methods is null")

        try:
            calculation_results = {}
            for method in methods:
                if method in (MethodFilter.FJ_MOCK, MethodFilter.FJ_MOCK.value):
                    calculation_results[method] = await self.calc_fj_mock(project, normalized_datasets)
                elif method in (MethodFilter.NRECA, MethodFilter.NRECA.value):
                    calculation_results[method] = await self.calc_nreca(project, normalized_datasets)
            
            return calculation_results
            
        except Exception as e:
            raise e

    async def calc_fj_mock(self, project, normalized_datasets) -> dict:
        # prepare result variable
        fj_mock_results = {}

        # Normalize parameters to float to maintain type consistency without altering formulas
        project = {
            **project,
            "parameters": {
                k: float(v) if v is not None else 0.0 
                for k, v in project.get("parameters", {}).items()
            }
        }
        if "groudwater_storage_coefficient" not in project["parameters"]:
            project["parameters"]["groudwater_storage_coefficient"] = project["parameters"].get("runoff_coefficient", 0.0)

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
            evapotraspiration_potensial = float(normalized_dataset['evapotranspiration_in_mm'] or 0)
            sun_shine_hours = float(normalized_dataset['sun_shine_hours'] or 0)
            exposed_surface_factor = float(project['parameters'].get('exposed_surface_factor', 0) or 0)
            evapotranspiration_actual = evapotraspiration_potensial * (1 - exposed_surface_factor * (1 - sun_shine_hours))
            
            # Water Surplus (WS) and DeltaSS
            # Formula : 
            # WS = P - ETa - deltaSS
            # where : 
            # P = Precipitation (mm/day)
            # ETa = Limited / Actual evapotranspiration (mm/day)
            # deltaSS = Change in soil water storage (mm/day)
            net_input = normalized_dataset['rainfall_in_mm'] - evapotranspiration_actual

            drawdown = 0.0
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
                infiltration_coefficient = float(project['parameters'].get('infiltration_coefficient') or project['parameters'].get('infiltration_coefficitent') or 0)
                drawdown = (1 - normalized_dataset['raindays']/normalized_dataset['total_days']) * infiltration_coefficient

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
            basin_area = float(project['parameters'].get('basin_area_in_km2', 100.0) or 100.0)
            dependable_flow = (total_discharge * basin_area) / (86.4 * normalized_dataset['total_days'])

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

        # Normalize parameters to float to maintain type consistency without altering formulas
        project = {
            **project,
            "parameters": {
                k: float(v) if v is not None else 0.0 
                for k, v in project.get("parameters", {}).items()
            }
        }

        # Get Annual data
        dataset_uid = project.get("dataset", {}).get("uid") if isinstance(project, dict) and project.get("dataset") else getattr(project, "dataset_uid", None)
        annual_normalized_dataset = await self.dataset_repository.get_annual_normalized_by_dataset_id_and_resolution(dataset_uid, 'annual')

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
            basin_area = float(project['parameters'].get('basin_area_in_km2', 100.0) or 100.0)
            dependable_flow = (total_discharge * basin_area) / (86.4 * normalized_dataset['total_days'])
            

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
            
        return nreca_results
            
    """ Get a value from a dictionary or an object attribute. """
    def _get_field(self, data: object, field_name: str, default: object = None) -> object:
        if isinstance(data, dict):
            return data.get(field_name, default)
        return getattr(data, field_name, default)

    """ Check if the method name contain or is NRECA. """
    def _is_nreca(self, method_name: object) -> bool:
        val = getattr(method_name, "value", method_name)
        cleaned_name = str(val).lower().replace(" ", "").replace("-", "").replace("_", "")
        return cleaned_name == "nreca" or "nreca" in cleaned_name

    """ Check if the method name contain or is FJ Mock. """
    def _is_fj_mock(self, method_name: object) -> bool:
        val = getattr(method_name, "value", method_name)
        cleaned_name = str(val).lower().replace(" ", "").replace("-", "").replace("_", "")
        return cleaned_name in ("fjmock", "mock") or "fjmock" in cleaned_name

    """ Find the matching key in the in-memory results dictionary. """
    def _find_method_key(self, in_memory_results: dict, method_type: str) -> object | None:
        for key in in_memory_results.keys():
            if method_type == "nreca" and self._is_nreca(key):
                return key
            if method_type == "fj-mock" and self._is_fj_mock(key):
                return key
        return None

    """ Extract total discharge values from calculation results data. Supports nested dictionary structure or list of records. """
    def _extract_simulated_discharge(self, method_data: object) -> list[float]:
        if not method_data:
            return []

        simulated_values: list[float] = []

        # IF Results structured as nested dictionary by date and period
        if isinstance(method_data, dict):
            for _date_key, periods in method_data.items():
                if isinstance(periods, dict):
                    for _period_key, record in periods.items():
                        if isinstance(record, dict):
                            simulated_values.append(float(record.get("total_discharge") or 0.0))
                        elif isinstance(record, (int, float, Decimal)):
                            simulated_values.append(float(record))
                elif isinstance(periods, (int, float, Decimal)):
                    simulated_values.append(float(periods))

        # IF Results structured as a list of records
        elif isinstance(method_data, list):
            for item in method_data:
                if isinstance(item, dict):
                    simulated_values.append(float(item.get("total_discharge") or 0.0))
                elif isinstance(item, (int, float, Decimal)):
                    simulated_values.append(float(item))

        return simulated_values

    """ Retrieve observed discharge dataset from database or simulation payload. """
    async def _get_observed_discharge_dataset(self, simulation: object) -> list[float]:
        # 1. Look for dataset UID
        dataset_uid = self._get_field(simulation, "dataset_uid")
        if not dataset_uid:
            dataset = self._get_field(simulation, "dataset")
            dataset_uid = self._get_field(dataset, "uid")

        observed_discharge: list[float] = []

        # 2. Fetch from repository if dataset UID is available
        if dataset_uid:
            resolution = self._get_field(simulation, "resolution")
            if not resolution:
                project_uid = self._get_field(simulation, "project_uid")
                if project_uid:
                    project = await self.project_repository.get_by_uid(project_uid)
                    if project:
                        resolution = project.get("resolution") if isinstance(project, dict) else getattr(project, "resolution", None)

            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                dataset_uid, resolution
            )
            if normalized_datasets:
                observed_discharge = [
                    float(row.get("observed_discharge_q") or 0.0)
                    for _, row in normalized_datasets
                ]
            else:
                timeseries = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
                if timeseries:
                    observed_discharge = [
                        float(getattr(ts, "observed_discharge_q", 0.0) or 0.0)
                        for ts in timeseries
                    ]

        # 3. Fallback: payload directly contains observed_discharge
        elif isinstance(simulation, dict) and "observed_discharge" in simulation:
            observed_discharge = [float(x or 0.0) for x in simulation["observed_discharge"]]

        return observed_discharge

    async def _get_discharges_by_method(
        self,
        method_type: str,
        in_memory_results: dict | None,
        simulation_uid: uuid.UUID | str | None,
        observed_discharge_dataset: list[float]
    ) -> tuple[list[float], list[float]]:
        # Extract matched observed and simulated discharge series for a method.
        # Both lists are trimmed to the same length for pairwise metric calculation.
        observed_list: list[float] = []
        simulated_list: list[float] = []

        # From in-memory calculation results if available
        if in_memory_results and isinstance(in_memory_results, dict):
            matched_key = self._find_method_key(in_memory_results, method_type)
            if matched_key and matched_key in in_memory_results:
                method_data = in_memory_results[matched_key]
                simulated_list = self._extract_simulated_discharge(method_data)

                if observed_discharge_dataset:
                    observed_list = list(observed_discharge_dataset)

        # From database via simulation_repository if not found in memory
        if not simulated_list and simulation_uid:
            db_results = await self.simulation_repository.get_simulation_discharge_by_method(
                simulation_uid, method_type
            )
            for row_obs, row_sim in db_results:
                observed_list.append(float(row_obs or 0.0))
                simulated_list.append(float(row_sim or 0.0))

        # Fallback for observed discharge if still empty
        if not observed_list and observed_discharge_dataset:
            observed_list = list(observed_discharge_dataset)

        # Align lengths of observed and simulated lists
        min_length = min(len(observed_list), len(simulated_list))
        return observed_list[:min_length], simulated_list[:min_length]

    """ Calculate regression metrics (NSE, RMSE, R2, PBIAS) for a simulation. """
    async def calc_regression_metric(
        self,
        simulation: object,
        in_memory_results: dict | None = None
    ) -> dict:
        # Load observed discharge data
        observed_discharge_dataset = await self._get_observed_discharge_dataset(simulation)

        # Validate methods
        methods = self._get_field(simulation, "methods")
        if not methods:
            raise Exception("Simulation methods is empty")

        has_nreca = any(self._is_nreca(m) for m in methods)
        has_fj_mock = any(self._is_fj_mock(m) for m in methods)

        if not has_nreca and not has_fj_mock:
            raise Exception("Neither nreca nor fj-mock method found in simulation methods")

        # Get simulation UID and in-memory results if available
        simulation_uid = self._get_field(simulation, "uid")
        if in_memory_results is None:
            if isinstance(simulation, dict):
                in_memory_results = simulation.get("results") or simulation.get("calculation_results")
            elif hasattr(simulation, "results"):
                in_memory_results = getattr(simulation, "results")

        regression_metric_results: dict[str, dict[str, float] | float] = {}

        # Process NRECA metrics
        if has_nreca:
            obs_nreca, sim_nreca = await self._get_discharges_by_method(
                method_type = "nreca",
                in_memory_results = in_memory_results,
                simulation_uid = simulation_uid,
                observed_discharge_dataset = observed_discharge_dataset
            )
            if not obs_nreca or not sim_nreca:
                if not sim_nreca:
                    raise Exception("No simulated discharge data found for nreca simulation")
                raise Exception("No observed discharge data found for nreca simulation")

            regression_metric_results[MethodFilter.NRECA.value] = {
                "nse": await self.calc_nse(obs_nreca, sim_nreca),
                "rmse": await self.calc_rmse(obs_nreca, sim_nreca),
                "coefficient_of_determination": await self.calc_coefficient_of_determination(obs_nreca, sim_nreca),
                "pbias": await self.calc_pbias(obs_nreca, sim_nreca)
            }

        # Process FJ-Mock metrics
        if has_fj_mock:
            obs_fj, sim_fj = await self._get_discharges_by_method(
                method_type = "fj-mock",
                in_memory_results = in_memory_results,
                simulation_uid = simulation_uid,
                observed_discharge_dataset = observed_discharge_dataset
            )
            if not obs_fj or not sim_fj:
                if not sim_fj:
                    raise Exception("No simulated discharge data found for fj-mock simulation")
                raise Exception("No observed discharge data found for fj-mock simulation")

            regression_metric_results[MethodFilter.FJ_MOCK.value] = {
                "nse": await self.calc_nse(obs_fj, sim_fj),
                "rmse": await self.calc_rmse(obs_fj, sim_fj),
                "coefficient_of_determination": await self.calc_coefficient_of_determination(obs_fj, sim_fj),
                "pbias": await self.calc_pbias(obs_fj, sim_fj)
            }

        # Flatten metric keys if only one method was evaluated
        if len(regression_metric_results) == 1:
            single_metric = next(iter(regression_metric_results.values()))
            if isinstance(single_metric, dict):
                regression_metric_results.update({
                    "nse": single_metric["nse"],
                    "rmse": single_metric["rmse"],
                    "coefficient_of_determination": single_metric["coefficient_of_determination"],
                    "pbias": single_metric["pbias"]
                })

        return regression_metric_results

    """ Calculate Nash-Sutcliffe Efficiency (NSE). """
    async def calc_nse(self, observed: list[float], simulated: list[float]) -> float:
        # Formula:
        # NSE = 1 - ( sum((observed - simulated)^2) / sum((observed - mean(observed))^2) )
        observed_array = np.array(observed, dtype = float)
        simulated_array = np.array(simulated, dtype = float)

        mean_observed = np.mean(observed_array)
        numerator = np.sum((observed_array - simulated_array) ** 2)
        denominator = np.sum((observed_array - mean_observed) ** 2)

        if denominator == 0:
            return float("nan")

        nse = 1.0 - (numerator / denominator)
        return float(nse)

    async def calc_rmse(self, observed: list[float], simulated: list[float]) -> float:
        """ Calculate Root Mean Squared Error (RMSE)."""
        # Formula:
        # MSE = mean( (observed - simulated)^2 )
        # RMSE = sqrt(MSE)

        # prepare observed and simulated data
        observed_array = np.array(observed, dtype = float)
        simulated_array = np.array(simulated, dtype = float)

        mse = np.mean((observed_array - simulated_array) ** 2)
        rmse = np.sqrt(mse)

        return float(rmse)

    """ Calculate Coefficient of Determination (R^2), calculated as the square of the Pearson correlation coefficient. """
    async def calc_coefficient_of_determination(self, observed: list[float], simulated: list[float]) -> float:
        # Prepare observed and simulated data
        observed_array = np.array(observed, dtype = float)
        simulated_array = np.array(simulated, dtype = float)

        # Pearson correlation requires at least 2 points and non-constant data
        if len(observed_array) < 2 or np.all(observed_array == observed_array[0]) or np.all(simulated_array == simulated_array[0]):
            return 0.0

        correlation_matrix = np.corrcoef(observed_array, simulated_array)
        r_value = correlation_matrix[0, 1]

        if np.isnan(r_value):
            return 0.0

        return float(r_value ** 2)

    """ Calculate Percent Bias (PBIAS). """
    async def calc_pbias(self, observed: list[float], simulated: list[float]) -> float:
        # Formula:
        # PBIAS = ( sum(observed - simulated) / sum(observed) ) * 100

        # prepare observed and simulated data
        observed_array = np.array(observed, dtype = float)
        simulated_array = np.array(simulated, dtype = float)

        sum_observed = np.sum(observed_array)
        if sum_observed == 0:
            return float("nan")

        pbias = (np.sum(observed_array - simulated_array) / sum_observed) * 100.0
        return float(pbias)
        