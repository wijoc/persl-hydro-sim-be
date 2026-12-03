import uuid
from datetime import datetime
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.shared.schemas import PaginationResponse, FormattedDatetime
from app.modules.basins.schemas.basin_data import *


class BasinResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    name: str
    area: float = Field(
        validation_alias = AliasChoices("area_in_m2", "areaInM2")
    )
    country: str
    region: str
    status: str
    project_count: int
    last_updated_at: FormattedDatetime | None = Field(
        validation_alias = AliasChoices("last_updated_at", "lastUpdatedAt", "updated_at", "updatedAt")
    )

class BasinListResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )
    data: list[BasinResponse]
    metadata: PaginationResponse

class BasinDetailResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )

    id: int
    uid: uuid.UUID
    name: str
    description: str | None = None
    country: str
    region: str
    status: str
    river_name: str
    river_length: float | None = None
    area: float = Field(
        validation_alias = AliasChoices("area_in_m2", "areaInM2")
    )
    avg_elevation: float = Field(
        validation_alias = AliasChoices("avg_elevation_in_m", "avgElevationInM")
    )
    slope_percentage: float
    created_at: FormattedDatetime
    last_updated_at: FormattedDatetime | None = None
    center_coordinate: BasinCenterCoordinate
    parameters: BasinParameters # Keep using decimal and not float to prevent precision loss
    land_usages: list[BasinLandUsages]
    soil_types: list[BasinSoilTypes]
    polygons: list[Coordinate] # Keep using decimal and not float to prevent precision loss

class BasinOptionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str

class BasinOptionMapResponse(BasinOptionResponse):
    country: str
    region: str
    area: float = Field(
        validation_alias = AliasChoices("area_in_m2", "areaInM2", "area"),
        serialization_alias = "area",
    )

class BasinSummaryResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    total_basin: int
    total_active: int
    total_inactive: int # draft, inactive, require
    total_basin_with_project: int
