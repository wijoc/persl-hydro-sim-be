from decimal import Decimal
from enum import Enum
from numbers import Number
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, ValidationInfo, field_validator

from pydantic.alias_generators import to_camel


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    WAITING_DATASET = "waiting_dataset"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"

class MethodFilter(str, Enum):
    FJ_MOCK = "fj-mock"
    NRECA = "nreca"

class OutputResolution(str, Enum):
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"


# Fraction 0..1 with step 0.0001, stored as Numeric(5, 4)
Fraction = Annotated[Decimal, Field(ge = 0, le = 1, max_digits = 5, decimal_places = 4)]

# Initial storage with step 0.0001, stored as Numeric(10, 4)
InitialStorage = Annotated[Decimal, Field(ge = 0, max_digits = 10, decimal_places = 4)]

# ET constant with step 0.0001, stored as Numeric(5, 4) (max 9.9999)
EtConstant = Annotated[Decimal, Field(max_digits = 5, decimal_places = 4)]
PsychrometricConstant = Annotated[Decimal, Field(max_digits = 8, decimal_places = 6)] # FAO-56 shortcut constant is 0.000665

# Optional parameters, fallback to basin default parameters when not provided
ET_PARAMETER_KEYS = (
    "soil_heat_flux_density",
    "shortcut_constant",
    "correction_factor",
    "aerodynamic_roughness_multiplier",
    "static_buoyancy_constant",
    "wind_sensitivity_scaling_factor",
    "angstrom_regression_constant",
    "albedo",
)


class HydrologyParameters(BaseModel):
    """
        Base hydrology parameters
        Used by create project endpoint and create calibration request body
    """
    infiltration_coefficient: Fraction
    runoff_coefficient: Fraction
    soil_moisture_capacity: Annotated[Decimal, Field(gt = 0, max_digits = 10, decimal_places = 2)]
    baseflow_factor: Fraction
    exposed_surface_factor: Fraction
    initial_soil_moisture: InitialStorage
    initial_groundwater_storage: InitialStorage

    # ET constants
    soil_heat_flux_density: EtConstant | None = None # can be negative (heat flux out of the soil)
    shortcut_constant: Annotated[PsychrometricConstant, Field(ge = 0)] | None = None
    correction_factor: Annotated[EtConstant, Field(ge = 0)] | None = None
    aerodynamic_roughness_multiplier: Annotated[EtConstant, Field(ge = 0)] | None = None
    static_buoyancy_constant: Annotated[EtConstant, Field(ge = 0)] | None = None
    wind_sensitivity_scaling_factor: Annotated[EtConstant, Field(ge = 0)] | None = None

    # Pre processor data / geo astronomical data
    angstrom_regression_constant: Fraction | None = None
    albedo: Fraction | None = None

    @field_validator("initial_soil_moisture")
    @classmethod
    def validate_initial_soil_moisture(cls, value: Decimal, info: ValidationInfo) -> Decimal:
        # Soil moisture can not start above the soil capacity
        capacity = info.data.get("soil_moisture_capacity")
        if capacity is not None and value > capacity:
            raise ValueError("must be less than or equal to soilMoistureCapacity")
        return value
