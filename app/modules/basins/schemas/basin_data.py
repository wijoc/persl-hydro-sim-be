from decimal import Decimal
from numbers import Number
from pydantic import BaseModel, ConfigDict, Field, AliasChoices

from pydantic.alias_generators import to_camel


class BasinCenterCoordinate(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )

    center_latitude: Decimal
    center_longitude: Decimal

class Coordinate(BaseModel): 
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )

    latitude: Decimal
    longitude: Decimal

class BasinParameters(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )

    soil_moisture_capacity: Decimal = Field(
        validation_alias=AliasChoices("soil_moisture_capacity_in_mm", "soil_moisture_capacity", "soilMoistureCapacity")
    )
    infiltration_coefficient: Decimal
    exposed_surface_factor: Decimal
    runoff_coefficient: Decimal
    baseflow_factor: Decimal

class BasinLandUsages(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )

    label: str
    percentage: float

class BasinSoilTypes(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )

    label: str
    percentage: float