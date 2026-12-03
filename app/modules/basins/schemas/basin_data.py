from decimal import Decimal
from enum import Enum
from numbers import Number
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, PlainSerializer

from pydantic.alias_generators import to_camel

from app.shared.schemas.hydrology_data import Fraction, EtConstant, NonNegativeEtConstant, PsychrometricConstant


class BasinCenterCoordinate(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    center_latitude: Decimal
    center_longitude: Decimal

# Decimal keeps the request value as-is, serialized back as a JSON number (not a string)
# This will handle both input string and number from client0-side
CoordinateValue = Annotated[Decimal, PlainSerializer(float, return_type = float, when_used = "json")]

class Coordinate(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    latitude: CoordinateValue
    longitude: CoordinateValue

class BasinParameters(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    soil_moisture_capacity: Decimal = Field(
        validation_alias = AliasChoices("soil_moisture_capacity_in_mm", "soil_moisture_capacity", "soilMoistureCapacity")
    )
    infiltration_coefficient: Decimal
    exposed_surface_factor: Decimal
    runoff_coefficient: Decimal
    baseflow_factor: Decimal

    # ET constants, optional : empty -> fallback to settings, then FAO_ET_DEFAULTS
    soil_heat_flux_density: EtConstant | None = None # can be negative (heat flux out of the soil)
    shortcut_constant: PsychrometricConstant | None = None
    correction_factor: NonNegativeEtConstant | None = None
    aerodynamic_roughness_multiplier: NonNegativeEtConstant | None = None
    static_buoyancy_constant: NonNegativeEtConstant | None = None
    wind_sensitivity_scaling_factor: NonNegativeEtConstant | None = None

    # Pre processor data / geo astronomical data
    angstrom_regression_constant: Fraction | None = None
    albedo: Fraction | None = None

class BasinLandUsages(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    name: str
    percentage: float

class BasinSoilTypes(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    name: str
    percentage: float

class BasinStatus(str, Enum):
    active = "active"
    inactive = "inactive"
    draft = "draft"
    require = "require"


class BasinSoilTypeInput(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    percentage: Annotated[Decimal, Field(ge=0, le=100)]


class BasinLandUsageInput(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    percentage: Annotated[Decimal, Field(ge=0, le=100)]