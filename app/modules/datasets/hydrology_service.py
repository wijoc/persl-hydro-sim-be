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

from app.shared.helpers.hydrology_helper import HydrologyHelper
from app.shared.utils.object_util import ObjectUtil


"""
Hydrolocy Service Class
All hydrological calculations related to flow calculation and/or water discharge should be done in this class

Personal Note :
- Use `triple-"` for method description and `#` for psudeo-code
- Use underscore_snake_case for variable and method naming convention that visibility is private
"""
class HydrologyService:
    # Exceedance probability (%) for dependable flow Q20, Q50, Q80
    DEPENDABLE_FLOW_EXCEEDANCES = (20, 50, 80)
    # Fewer years leave too few values per period to rank, see docs/dependable_flow.md
    MIN_DEPENDABLE_FLOW_YEARS = 3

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

    async def run_dependable_flow_calculation(self, project_uid: uuid.UUID, parameter_change: list[dict] | None = None):
        # Get project by uid
        project = await self.project_repository.get_by_uid(project_uid)

        # Check project status
        if not project:
            raise Exception("Project not found")

        # Calibration run, override project parameters with calibrated values
        project = HydrologyHelper.apply_parameter_change(project, parameter_change)

        project_status = project.get("status") if isinstance(project, dict) else project.status
        allowed_statuses = (
            ProjectStatus.READY, ProjectStatus.READY.value,
            ProjectStatus.RUNNING, ProjectStatus.RUNNING.value,
            ProjectStatus.COMPLETED, ProjectStatus.COMPLETED.value,
            ProjectStatus.DRAFT, ProjectStatus.DRAFT.value,
        )
        if project_status not in allowed_statuses:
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
        # Groundwater recession constant (K), use method parameter if set, fallback to runoff coefficient
        if "groudwater_storage_coefficient" not in project["parameters"]:
            project["parameters"]["groudwater_storage_coefficient"] = HydrologyHelper.get_method_parameter(
                project, "fj-mock", "groundwater_recession_coeff", project["parameters"].get("runoff_coefficient", 0.0)
            )
        recession_constant = project["parameters"]["groudwater_storage_coefficient"]
        initial_soil_moisture = HydrologyHelper.get_method_parameter(project, "fj-mock", "initial_soil_moisture", project['parameters']['initial_soil_moisture'])
        initial_groundwater_storage = HydrologyHelper.get_method_parameter(project, "fj-mock", "initial_groundwater_storage", project['parameters']['initial_groundwater_storage'])
        basin_area = HydrologyHelper.get_basin_area_in_km2(project)

        # Loop dataset and run water balance calculation
        previous_ss = initial_soil_moisture
        previous_gs = initial_groundwater_storage
        for index, normalized_dataset in normalized_datasets:
            # get initial soil moisture storage
            if index < 1:
                previous_ss = initial_soil_moisture
                previous_gs = initial_groundwater_storage

            # set data record for current index
            start_soil_moisture = previous_ss
            start_groundwater_storage = previous_gs

            # Limited Evapotranspiration (ETa), KP-01 / Mock (1973)
            # Formula :
            # dE / ETo = (m / 20) * (18 - n)
            # ETa = ETo - dE
            # where :
            # ETa = Limited / Actual evapotranspiration (mm/period)
            # ETo = Potential evapotranspiration (mm/period)
            # dE = Evapotranspiration reduction (mm/period)
            # m = Exposed surface factor (%), 0 - 50 %
            # n = Number of rainy days in a month (days, rainy days in a shorter period are scaled to monthly equivalent)
            # Previous sunshine based formula : ETa = ETo * (1 - m * (1 - relative sunshine))
            evapotraspiration_potensial = float(normalized_dataset['evapotranspiration_in_mm'] or 0)
            exposed_surface_factor = float(project['parameters'].get('exposed_surface_factor', 0) or 0)
            exposed_surface_percentage = exposed_surface_factor * 100.0 if exposed_surface_factor <= 1.0 else exposed_surface_factor
            monthly_rainy_days = float(normalized_dataset['raindays'] or 0) * 30.0 / float(normalized_dataset['total_days'] or 30)
            evapotranspiration_ratio = (exposed_surface_percentage / 20.0) * (18.0 - monthly_rainy_days) / 100.0
            evapotranspiration_actual = evapotraspiration_potensial - (evapotraspiration_potensial * evapotranspiration_ratio)

            # Water Surplus (WS) and DeltaSS
            # Formula :
            # WS = P - ETa - deltaSS
            # where :
            # WS = Water surplus (mm/period)
            # P = Precipitation (mm/period)
            # ETa = Limited / Actual evapotranspiration (mm/period)
            # deltaSS = Change in soil water storage (mm/period), capped by soil moisture capacity (mm)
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
                # where :
                # d = Drawdown (-, dimensionless)
                # rainday = Number of rainy days in the period (days)
                # total_days = Number of days in the period (days)
                # infiltration_coefficitent = Infiltration coefficient (-, 0 - 1)
                infiltration_coefficient = float(project['parameters'].get('infiltration_coefficient') or project['parameters'].get('infiltration_coefficitent') or 0)
                drawdown = (1 - normalized_dataset['raindays']/normalized_dataset['total_days']) * infiltration_coefficient

                # update the current_ss, KP-01 / Mock (1973)
                # Formula :
                # SMS = SMS_n-1 + (P - ETa)
                # where :
                # SMS = Soil moisture storage at the end of the period (mm), floored at 0
                # SMS_n-1 = Previous soil moisture storage (mm)
                # P - ETa = Net input (mm/period)
                # drawdown above is kept for reporting only
                # Previous drawdown based formula : SMS = SMS_n-1 * (1 - d)
                current_ss = max(0.0, previous_ss + net_input)

                # calculate deltaSS
                delta_ss = current_ss - previous_ss

                # Set water surplus
                water_surplus = 0

            # set nex previous_ss
            previous_ss = current_ss

            # Infiltration (I)
            # Formula :
            # I = WS * Infiltration Coefficient
            # where :
            # I = Infiltration (mm/period)
            # WS = Water surplus (mm/period)
            # Infiltration Coefficient = (-, 0 - 1)
            infiltration = water_surplus * project['parameters']['infiltration_coefficient']

            # Direct Run-off (DRO)
            # Formule :
            # DRO = WS - I
            # where :
            # DRO = Direct run-off (mm/period)
            # WS = Water surplus (mm/period)
            # I = Infiltration (mm/period)
            direct_runoff = water_surplus - infiltration

            # Groundwater Storage Ledger (GSn)
            # Formula :
            # GSn = (K * GSn-1) + 0.5 * (1 + K) * Infiltration
            # where :
            # GSn = Groundwater storage at the end of the period (mm)
            # K = Groundwater recession constant (-, 0 - 1, groundwater_recession_coeff, fallback to runoff coefficient)
            # GS_n-1 = Previous groundwater storage (mm)
            # Infiltration = Infiltration (mm/period)
            groundwater_storage = (recession_constant * previous_gs) + 0.5 * (1 + recession_constant) * infiltration

            # Base Flow (BF)
            # Formula :
            # BF = 0.5 * (1 + K) * GS_n-1
            # where :
            # BF = Base flow (mm/period)
            # K = Groundwater recession factor or Runoff coefficient (-, 0 - 1)
            # GS_n-1 = Previous groundwater storage (mm)
            delta_groundwater_storage = groundwater_storage - previous_gs
            base_flow = max(0.0, infiltration - delta_groundwater_storage)

            # set current gs as previous_gs
            previous_gs = groundwater_storage

            # Total Discharge (Q) - River Flow
            # Formula :
            # Q = DRO + BF
            # where :
            # Q = Total discharge (mm/period)
            # DRO = Direct Run-off (mm/period)
            # BF = Base Flow (mm/period)
            total_discharge = direct_runoff + base_flow

            # Total run-off (TRO)
            # Formula :
            # TRO = (Q X Basin Area in km2) / (86.4 * D)
            # where
            # TRO = Total run-off (m3/s)
            # Q = Total Discharge (mm/period)
            # Basin Area = (km2)
            # D = number of days in the period (days)
            # 86.4 = unit conversion, 1 mm/day over 1 km2 = 1000 m3/day = 1 / 86.4 m3/s
            total_run_off = (total_discharge * basin_area) / (86.4 * normalized_dataset['total_days'])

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
                'total_run_off': total_run_off
            }

        self._apply_dependable_flow(fj_mock_results)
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

        # NRECA method parameters, fallback to basin parameters
        psub = HydrologyHelper.get_method_parameter(project, "nreca", "psub", project['parameters']['infiltration_coefficient'])
        nominal_capacity = HydrologyHelper.get_method_parameter(project, "nreca", "nominal_capacity", project['parameters']['soil_moisture_capacity'])
        initial_soil_moisture = HydrologyHelper.get_method_parameter(project, "nreca", "initial_soil_moisture", project['parameters']['initial_soil_moisture'])
        initial_groundwater_storage = HydrologyHelper.get_method_parameter(project, "nreca", "initial_groundwater_storage", project['parameters']['initial_groundwater_storage'])
        basin_area = HydrologyHelper.get_basin_area_in_km2(project)

        # Loop dataset and run water balance calculation
        previous_ss = initial_soil_moisture
        previous_gs = initial_groundwater_storage
        for index, normalized_dataset in normalized_datasets:
            # get initial soil moisture storage
            if index < 1:
                previous_ss = initial_soil_moisture
                previous_gs = initial_groundwater_storage

            # set data record for current index
            start_soil_moisture = previous_ss
            start_groundwater_storage = previous_gs

            # Calculate NOMINAL
            # Formula :
            # if SMC == empty : NOMINAL = 100 + (c * Annual Rainfall)
            # where
            # NOMINAL = Nominal soil moisture capacity (mm)
            # SMC = Soil moisture capacity / nominal_capacity parameter (mm)
            # c = runoff coefficient (-)
            # Annual Rainfall = mean annual rainfall over the dataset years (mm/year), AVG of the per-year annual rows
            # TODO: Set c as basin parameters
            c = 0.2
            if not nominal_capacity or (nominal_capacity == 0):
                nominal = 100 + (c * annual_normalized_dataset['rainfall_in_mm'])
            else:
                nominal = nominal_capacity

            # Calculate Moisture Ratio (MR)
            # Formula :
            # MR = S_t-1 / NOMINAL
            # where :
            # MR = Moisture ratio (-, dimensionless)
            # S_t-1 = previous soil moisture storage (mm)
            # NOMINAL = Nominal soil moisture capacity (mm)
            moisture_ratio = previous_ss / nominal

            # Actual Evapotranspiration AET / ET actual
            # Formula :
            # Implement KP-01 Wet Boundary :
            # IF : P - ET Potential >= 0 (Wet Boundary State) :
            # AET / ET Actual = ETo
            # IF : P - ET Potential < 0 (Dry Boundary State) :
            # AET / ET Actual = P + (ETo - P) * (1 - e^-MR)
            # where :
            # AET = Actual evapotranspiration (mm/period)
            # P = Rainfall (mm/period)
            # ETo = ET Potential (mm/period)
            # MR = Moisture ratio (-)
            # e = euler's number = approx. 2.71828
            net_input = normalized_dataset['rainfall_in_mm'] - normalized_dataset['evapotranspiration_in_mm']
            if net_input >= 0:
                evapotranspiration_actual = normalized_dataset['evapotranspiration_in_mm']
            else:
                evapotranspiration_actual = normalized_dataset['rainfall_in_mm'] + (normalized_dataset['evapotranspiration_in_mm'] - normalized_dataset['rainfall_in_mm']) * (1 - math.exp(-moisture_ratio))

            # Water Balance
            # Formula :
            # water_balance = P - AET
            # where :
            # water_balance = (mm/period)
            # P = Rainfall (mm/period)
            # AET = Actual evapotranspiration (mm/period)
            water_balance = normalized_dataset['rainfall_in_mm'] - evapotranspiration_actual

            # Excess Moisture Ratio (E)
            # Formula :
            # E = 0.5 * (1 + tanh((MR - 1) / 0.52))
            # where :
            # E = Excess moisture ratio (-, 0 - 1)
            # MR = Moisture ratio (-)
            # E rises toward 1 as storage exceeds NOMINAL (Crawford & Thurin, 1981)
            excess_moisture_ratio = 0.5 * (1 + math.tanh((moisture_ratio - 1) / 0.52))

            # Water Excess
            # Formula :
            # water_excess = E * water_balance
            # where :
            # water_excess = (mm/period)
            # E = Excess moisture ratio (-)
            # water_balance = (mm/period)
            water_excess = max(0.0, excess_moisture_ratio * water_balance) if water_balance > 0 else 0.0

            # Delta Soil Moisture
            # Formula :
            # delta_ss = water_balance - water_excess
            # where :
            # delta_ss = Change in soil moisture storage (mm/period)
            # water_balance = (mm/period)
            # water_excess = (mm/period)
            # Storage (mm) is floored at 0 is not capped at NOMINAL, MR > 1 is valid in NRECA
            delta_soil_moisture = water_balance - water_excess
            current_ss = max(0.0, previous_ss + delta_soil_moisture)
            delta_soil_moisture = current_ss - previous_ss

            # set current ss as previous_ss
            previous_ss = current_ss

            # Direct Surface Flow (DF)
            # Formula :
            # DF = water_excess * (1 - PSUB)
            # where :
            # DF = Direct surface flow (mm/period)
            # water_excess = (mm/period)
            # PSUB = fraction of excess going to subsurface (-, 0 - 1, psub, fallback to infiltration coefficient)
            direct_surface_flow = water_excess * (1 - psub)

            # Aquifier Recharge (RECH)
            # Formula :
            # RECH = Water_excess * PSUB
            # where :
            # RECH = Aquifer recharge (mm/period)
            # Water_excess = (mm/period)
            # PSUB = (-, 0 - 1)
            recharge = water_excess * psub

            # Accumulated Aquifier Balance / Groundwater Storage (GGWSt)
            # Formula :
            # GWSt = Previous GWS + RECH
            # where :
            # GWSt = Groundwater storage before baseflow (mm)
            # Previous GWS = Previous end groundwater storage (mm)
            # RECH = Aquifer recharge (mm/period)
            groundwater_storage = previous_gs + recharge

            # Groundwater BaseFlow output (GWF)
            # Formula :
            # GWF = GWF Parameter * GWSt
            # where :
            # GWF = Groundwater flow (mm/period)
            # GWF Parameter = baseflow factor (-, 0 - 1, fraction released per period)
            # GWSt = Groundwater storage before baseflow (mm)
            groundwater_flow = project['parameters']['baseflow_factor'] * groundwater_storage

            # Finalize Aquifer State Storage (GWS_end)
            # Formula :
            # GWS_end = GWSt - GWF
            # where :
            # GWS_end = Groundwater storage at the end of the period (mm), floored at 0
            # GWSt = Groundwater storage before baseflow (mm)
            # GWF = Groundwater flow (mm/period)
            groundwater_storage_end = max(0.0, groundwater_storage - groundwater_flow)

            # set gws_end gs as previous_gs
            previous_gs = groundwater_storage_end

            # Total Discharge (Q)
            # Formula :
            # Q = DF + GWF
            # where :
            # Q = Total discharge (mm/period)
            # DF = Direct surface flow (mm/period)
            # GWF = Groundwater flow (mm/period)
            total_discharge = direct_surface_flow + groundwater_flow

            # Total run-off (TRO)
            # Formula :
            # TRO = (Q X Basin Area in km2) / (86.4 * D)
            # where
            # TRO = Total run-off (m3/s)
            # Q = Total Discharge (mm/period)
            # Basin Area = (km2)
            # D = number of days in the period (days)
            # 86.4 = unit conversion, 1 mm/day over 1 km2 = 1000 m3/day = 1 / 86.4 m3/s
            total_run_off = (total_discharge * basin_area) / (86.4 * normalized_dataset['total_days'])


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
                'total_run_off': total_run_off,
            }

        self._apply_dependable_flow(nreca_results)
        return nreca_results

    """ Attach dependable flow per period (Q20, Q50, Q80) to every record of a method result. """
    def _apply_dependable_flow(self, method_results: dict) -> None:
        # Dependable Flow per period (Qn), basic month method with Weibull plotting position
        # Formula :
        # P = m / (N + 1) * 100%
        # Qn = TRO where P = n%, linearly interpolated between ranks
        # where :
        # Qn = Dependable flow of a period, flow that period equals or exceeds in n% of the years (m3/s)
        # P = Exceedance probability (%)
        # m = Rank of TRO, sorted from largest to smallest (1 = largest)
        # N = Number of years
        # TRO = Total run-off (m3/s)
        # Grouping : per period of the year across years (every January together, every Feb W1 together, ...)
        # Fewer than MIN_DEPENDABLE_FLOW_YEARS years leaves Qn null, a period has too few values to rank.
        # The whole-record flow duration curve is calc_flow_duration, see docs/dependable_flow.md
        enough_years = len({result_date.year for result_date in method_results}) >= self.MIN_DEPENDABLE_FLOW_YEARS
        groups: dict[tuple, list[dict]] = {}
        for result_date, periods in method_results.items():
            for period_index, record in periods.items():
                groups.setdefault((result_date.month, period_index), []).append(record)

        for records in groups.values():
            dependable_flows = (
                self.calc_flow_duration([r.get('total_run_off') for r in records])
                if enough_years else dict.fromkeys(f'q{exceedance}' for exceedance in self.DEPENDABLE_FLOW_EXCEEDANCES)
            )
            for record in records:
                record.update(dependable_flows)

    """ Get Q20, Q50, Q80 of run-off values ranked together """
    def calc_flow_duration(self, run_offs: list) -> dict[str, float | None]:
        sorted_run_offs = sorted((float(r) for r in run_offs if r is not None), reverse = True)
        return {
            f'q{exceedance}': self._calc_dependable_flow(sorted_run_offs, exceedance)
            for exceedance in self.DEPENDABLE_FLOW_EXCEEDANCES
        }

    """ Get flow exceeded `exceedance`% of the time from run-off values sorted descending. """
    def _calc_dependable_flow(self, sorted_run_offs: list[float], exceedance: int) -> float | None:
        if not sorted_run_offs:
            return None

        total = len(sorted_run_offs)
        probabilities = [(rank / (total + 1)) * 100 for rank in range(1, total + 1)]
        # np.interp clamps to the largest / smallest value outside the ranked probability range
        return float(np.interp(exceedance, probabilities, sorted_run_offs))

    """ Retrieve observed discharge dataset from database or simulation payload. """
    async def _get_observed_discharge_dataset(self, simulation: object) -> list[float]:
        # 1. Look for dataset UID
        dataset_uid = ObjectUtil.get_field(simulation, "dataset_uid")
        if not dataset_uid:
            dataset = ObjectUtil.get_field(simulation, "dataset")
            dataset_uid = ObjectUtil.get_field(dataset, "uid")

        observed_discharge: list[float] = []

        # 2. Fetch from repository if dataset UID is available
        if dataset_uid:
            resolution = ObjectUtil.get_field(simulation, "resolution")
            if not resolution:
                project_uid = ObjectUtil.get_field(simulation, "project_uid")
                if project_uid:
                    project = await self.project_repository.get_by_uid(project_uid)
                    if project:
                        resolution = project.get("resolution") if isinstance(project, dict) else getattr(project, "resolution", None)

            normalized_datasets = await self.dataset_repository.get_normalized_by_dataset_id_and_resolution(
                dataset_uid, resolution
            )
            if normalized_datasets:
                observed_discharge = [
                    float(row.get("observed_discharge_q")) if row.get("observed_discharge_q") is not None else None
                    for _, row in normalized_datasets
                ]
            else:
                timeseries = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
                if timeseries:
                    observed_discharge = [
                        float(getattr(ts, "observed_discharge_q")) if getattr(ts, "observed_discharge_q", None) is not None else None
                        for ts in timeseries
                    ]

        # 3. Fallback: payload directly contains observed_discharge
        elif isinstance(simulation, dict) and "observed_discharge" in simulation:
            observed_discharge = [float(x) if x is not None else None for x in simulation["observed_discharge"]]

        return observed_discharge

    async def _get_discharges_by_method(
        self,
        method_type: str,
        in_memory_results: dict | None,
        simulation_uid: uuid.UUID | str | None,
        observed_discharge_dataset: list[float | None]
    ) -> tuple[list[float], list[float]]:
        # Extract matched observed and simulated discharge series for a method.
        # Both lists are trimmed to the same length for pairwise metric calculation.
        observed_list: list[float | None] = []
        simulated_list: list[float | None] = []

        # From in-memory calculation results if available
        if in_memory_results and isinstance(in_memory_results, dict):
            matched_key = HydrologyHelper.find_method_key(in_memory_results, method_type)
            if matched_key and matched_key in in_memory_results:
                method_data = in_memory_results[matched_key]
                simulated_list = HydrologyHelper.extract_simulated_discharge(method_data)

                if observed_discharge_dataset:
                    observed_list = list(observed_discharge_dataset)

        # From database via simulation_repository if not found in memory
        if not simulated_list and simulation_uid:
            db_results = await self.simulation_repository.get_simulation_discharge_by_method(
                simulation_uid, method_type
            )
            for row_obs, row_sim in db_results:
                observed_list.append(float(row_obs) if row_obs is not None else None)
                simulated_list.append(float(row_sim) if row_sim is not None else None)

        # Fallback for observed discharge if still empty
        if not observed_list and observed_discharge_dataset:
            observed_list = list(observed_discharge_dataset)

        # Align lengths of observed and simulated lists, skipping unmeasured or uncalculated periods
        filtered_obs: list[float] = []
        filtered_sim: list[float] = []
        min_length = min(len(observed_list), len(simulated_list))
        for obs, sim in zip(observed_list[:min_length], simulated_list[:min_length]):
            if obs is not None and sim is not None:
                filtered_obs.append(float(obs))
                filtered_sim.append(float(sim))

        return filtered_obs, filtered_sim

    """ Calculate regression metrics (NSE, RMSE, R2, PBIAS) for a simulation. """
    async def calc_regression_metric(
        self,
        simulation: object,
        in_memory_results: dict | None = None
    ) -> dict:
        # Load observed discharge data
        observed_discharge_dataset = await self._get_observed_discharge_dataset(simulation)

        # Validate methods
        methods = ObjectUtil.get_field(simulation, "methods")
        if not methods:
            raise Exception("Simulation methods is empty")

        has_nreca = any(HydrologyHelper.is_nreca(m) for m in methods)
        has_fj_mock = any(HydrologyHelper.is_fj_mock(m) for m in methods)

        if not has_nreca and not has_fj_mock:
            raise Exception("Neither nreca nor fj-mock method found in simulation methods")

        # Get simulation UID and in-memory results if available
        simulation_uid = ObjectUtil.get_field(simulation, "uid")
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
        # where :
        # NSE = (-, dimensionless, -inf - 1, 1 is a perfect fit)
        # observed, simulated = Observed discharge and total run-off (m3/s)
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
        # where :
        # MSE = ((m3/s)^2)
        # RMSE = (m3/s, same unit as discharge)
        # observed, simulated = Observed discharge and total run-off (m3/s)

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

        # Formula:
        # R^2 = r^2, r = Pearson correlation of observed and simulated
        # where :
        # R^2 = (-, 0 - 1)
        # observed, simulated = Observed discharge and total run-off (m3/s)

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
        # where :
        # PBIAS = (%), positive means the simulation underestimates
        # observed, simulated = Observed discharge and total run-off (m3/s)

        # prepare observed and simulated data
        observed_array = np.array(observed, dtype = float)
        simulated_array = np.array(simulated, dtype = float)

        sum_observed = np.sum(observed_array)
        if sum_observed == 0:
            return float("nan")

        pbias = (np.sum(observed_array - simulated_array) / sum_observed) * 100.0
        return float(pbias)
