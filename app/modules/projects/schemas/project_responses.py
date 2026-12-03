import uuid
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.basins.schemas.basin_responses import BasinOptionResponse
from app.shared.schemas import PaginationResponse, FormattedDatetime


class ProjectBasin(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    uid: uuid.UUID
    name: str
    country: str
    status: str

class ProjectParameters(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    # Same order as project create / calibration create request body
    infiltration_coefficient: Decimal | None = None
    runoff_coefficient: Decimal | None = None
    soil_moisture_capacity: Decimal | None = None
    baseflow_factor: Decimal | None = None
    exposed_surface_factor: Decimal | None = None
    # Initial storage
    initial_soil_moisture: Decimal | None = None
    initial_groundwater_storage: Decimal | None = None
    # ET constants
    soil_heat_flux_density: Decimal | None = None
    shortcut_constant: Decimal | None = None
    correction_factor: Decimal | None = None
    aerodynamic_roughness_multiplier: Decimal | None = None
    static_buoyancy_constant: Decimal | None = None
    wind_sensitivity_scaling_factor: Decimal | None = None
    # Pre processor data / geo astronomical data
    angstrom_regression_constant: Decimal | None = None
    albedo: Decimal | None = None

class ProjectDataset(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    uid: uuid.UUID
    name: str
    input_resolution: str
    start_date: FormattedDatetime
    end_date: FormattedDatetime

class ProjectOptionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator = to_camel,
        populate_by_name=True,
    )

    uid: uuid.UUID
    name: str

class ProjectResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    uid: uuid.UUID
    name: str
    basin: BasinOptionResponse
    dataset: ProjectDataset | None = None
    parent: ProjectOptionResponse | None = None
    methods: list[str]
    resolution: str
    status: str
    last_simulation_run: FormattedDatetime | None = None
    next_simulation_schedule: FormattedDatetime | None = None

class ProjectListResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator = to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )
    data: list[ProjectResponse]
    metadata: PaginationResponse

class ProjectDetailResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    uid: uuid.UUID
    name: str
    basin: BasinOptionResponse
    methods: list[str]
    resolution: str
    parent_project: ProjectOptionResponse | None = None
    is_scenario: bool
    basin: ProjectBasin
    parameters: ProjectParameters
    dataset: ProjectDataset | None = None
    status: str
    last_simulation_run: FormattedDatetime | None = None
    created_at: FormattedDatetime
    updated_at: FormattedDatetime

class SimulationMetricValues(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    nse: Decimal | None = None
    rmse: Decimal | None = None
    pbias: Decimal | None = None
    coefficient_of_determination: Decimal | None = None


class ProjectDetailStructuredResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        coerce_numbers_to_str = True
    )

    uid: uuid.UUID
    name: str
    type: str
    status: str | None = None
    methods: list[str] = []
    # Regression metrics per method, e.g. {"fj-mock": {...}, "nreca": {...}}. Only filled on simulation nodes
    metrics: dict[str, SimulationMetricValues] = {}
    date: str | None = None
    has_child: bool = False
    child: list[ProjectDetailStructuredResponse] = []

class MetricResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    simulation_uid: uuid.UUID | None = None
    simulation_name: str | None = None
    method: str | None = None
    value: Decimal | None = None
    date: str | None = None

class MethodMetricsResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    nse: list[MetricResponse] = []
    rmse: list[MetricResponse] = []
    pbias: list[MetricResponse] = []
    coefficient_of_determination: list[MetricResponse] = []

class ProjectDetailMetricResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str
    status: str | None = None
    metrics: dict[str, MethodMetricsResponse] = {}

class ProjectFilterResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name=True,
    )

    method: dict[str, str] | None = None
    resolution: dict[str, str] | None = None

class ProjectSummaryResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    total_projects: int
    total_draft: int
    total_ready_to_run: int
    total_running: int
    total_completed: int
    total_failed: int
