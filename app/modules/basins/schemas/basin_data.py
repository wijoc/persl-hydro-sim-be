from decimal import Decimal
from enum import Enum
from numbers import Number
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices

from pydantic.alias_generators import to_camel


class BasinCenterCoordinate(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    center_latitude: Decimal
    center_longitude: Decimal

class Coordinate(BaseModel): 
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    latitude: str
    longitude: str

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
    soil_heat_flux_density: Decimal
    shortcut_constant: Decimal
    correction_factor: Decimal
    aerodynamic_roughness_multiplier: Decimal
    static_buoyancy_constant: Decimal
    wind_sensitivity_scaling_factor: Decimal
    angstrom_regression_constant: Decimal
    albedo: Decimal

class BasinLandUsages(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    label: str
    percentage: float

class BasinSoilTypes(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True # "True" to allow both alias and regular field name
    )

    label: str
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