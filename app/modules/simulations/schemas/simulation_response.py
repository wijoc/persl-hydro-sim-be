import uuid

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.shared.schemas import FormattedDate

from app.modules.projects.schemas.project_responses import MethodMetricsResponse, ProjectParameters


class DischargeUnitResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    # Keyed by the same field name used in results / results.methods, so table header can look up its unit
    # Must match the units in the formula comments of HydrologyService.calc_fj_mock / calc_nreca
    rainy_days: str = "days"
    rainfall_in_mm: str = "mm/period"
    evapotranspiration_in_mm: str = "mm/period"
    observed_discharge: str = "m3/s"

    # Shared by both methods
    start_soil_moisture: str = "mm"
    end_soil_moisture: str = "mm"
    start_groundwater_storage: str = "mm"
    groundwater_storage: str = "mm"
    actual_evapotranspiration: str = "mm/period"
    net_input: str = "mm/period"
    total_discharge: str = "mm/period"
    total_run_off: str = "m3/s"
    q20: str = "m3/s"
    q50: str = "m3/s"
    q80: str = "m3/s"

    # FJ Mock only
    delta_soil_moisture: str = "mm/period"
    water_surplus: str = "mm/period"
    drawdown: str = "-" # (1 - raindays / total_days) * infiltration coefficient, dimensionless
    infiltration: str = "mm/period"
    direct_runoff: str = "mm/period"
    baseflow: str = "mm/period"

    # NRECA only
    nominal: str = "mm"
    moisture_ratio: str = "-"
    water_balance: str = "mm/period"
    water_excess: str = "mm/period"
    excess_moisture_ratio: str = "-"
    delta_ss: str = "mm/period"
    direct_surface_flow: str = "mm/period"
    recharge: str = "mm/period"
    groundwater_flow: str = "mm/period"
    groundwater_storage_end: str = "mm"

class MethodDischargeResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    # Shared by both methods
    start_soil_moisture: float | None = None
    end_soil_moisture: float | None = None
    start_groundwater_storage: float | None = None
    groundwater_storage: float | None = None
    actual_evapotranspiration: float | None = None
    net_input: float | None = None
    total_discharge: float | None = None
    total_run_off: float | None = None
    # Dependable flow of this period (m3/s), flow the period equals or exceeds in 20/50/80% of the years
    # Null for datasets shorter than 3 years, see docs/dependable_flow.md
    q20: float | None = None
    q50: float | None = None
    q80: float | None = None

    # FJ Mock only, null for NRECA
    delta_soil_moisture: float | None = None
    water_surplus: float | None = None
    drawdown: float | None = None
    infiltration: float | None = None
    direct_runoff: float | None = None
    baseflow: float | None = None

    # NRECA only, null for FJ Mock
    nominal: float | None = None
    moisture_ratio: float | None = None
    water_balance: float | None = None
    water_excess: float | None = None
    excess_moisture_ratio: float | None = None
    delta_ss: float | None = None
    direct_surface_flow: float | None = None
    recharge: float | None = None
    groundwater_flow: float | None = None
    groundwater_storage_end: float | None = None

class FlowDurationResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    # Flow duration curve over the whole record (m3/s), flow equalled or exceeded 20/50/80% of the time
    # Calculated from total_run_off of every result row on each request, not stored
    q20: float | None = None
    q50: float | None = None
    q80: float | None = None

class DischargeResultResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    date: FormattedDate
    period_index: int
    label: str
    rainy_days: int
    rainfall_in_mm: float | None = None
    evapotranspiration_in_mm: float | None = None
    observed_discharge: float | None = None
    # Keyed by method value ("nreca" or "fj-mock")
    methods: dict[str, MethodDischargeResponse] = {}

"""
    Response used byt :
        GET /simulations/{uid}/discharges
        GET /simulations/compare (as list)
        GET /projects/{uid}/simulation (without metrics and parameters)
        GET /projects/{uid}/calibrations/{calibration_uid}/simulation (without metrics)
    Fields are ordered from summary to detail : identity -> context -> parameters (input) -> metrics (score) -> units + results (table)
    Each item in `results` is one table row, chart datasets are built by mapping over `results`
"""
class SimulationDischargeResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    # Identity
    simulation_uid: uuid.UUID
    simulation_name: str
    display_name: str # Calibration name or project name for chart legend / table header
    status: str

    # Context
    project_uid: uuid.UUID
    calibration_uid: uuid.UUID | None = None
    resolution: str
    methods: list[str] = []

    # Input : project parameters, overridden by calibration parameter_change for calibration simulation
    parameters: ProjectParameters | None = None

    # Score : regression metrics keyed by method
    metrics: dict[str, MethodMetricsResponse] = {}

    # Flow duration curve keyed by method
    fdc: dict[str, FlowDurationResponse] = {}

    # Table : units is the header lookup for results
    units: DischargeUnitResponse = DischargeUnitResponse()
    results: list[DischargeResultResponse] = []
