from decimal import Decimal
from enum import Enum
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.modules.basins.schemas.basin_data import BasinParameters, Coordinate


class BasinStatus(str, Enum):
    active = "active"
    inactive = "inactive"
    draft = "draft"
    require = "require"


class BasinSoilTypeInput(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    soil_type_uid: uuid.UUID
    percentage: Annotated[Decimal, Field(ge=0, le=100)]


class BasinLandUsageInput(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    land_usage_uid: uuid.UUID
    percentage: Annotated[Decimal, Field(ge=0, le=100)]


class BasinCreateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    name: Annotated[str, Field(min_length=1, max_length=255)]
    description: Annotated[str | None, Field(default=None, max_length=1000)]
    country: Annotated[str, Field(min_length=1, max_length=100)]
    region: Annotated[str, Field(min_length=1, max_length=100)]
    river_name: Annotated[str, Field(min_length=1, max_length=255)]
    river_length: Annotated[Decimal, Field(ge=0)]
    center_latitude: Annotated[Decimal, Field(ge=-90, le=90)]
    center_longitude: Annotated[Decimal, Field(ge=-180, le=180)]
    area: Annotated[
        Decimal, 
        Field(
            gt=0,
            # validation_alias=AliasChoices("area", "area_in_m2", "areaInM2")
        )
    ]
    avg_elevation: Annotated[
        Decimal, 
        Field(
            ge=0,
            # validation_alias=AliasChoices("avg_elevation", "avgElevation", "avg_elevation_in_m", "avgElevationInM")
        )
    ]
    slope_percentage: Annotated[Decimal, Field(ge=0, le=100)]
    soil_types: Annotated[list[BasinSoilTypeInput], Field(min_length=1)]
    land_usages: Annotated[list[BasinLandUsageInput], Field(min_length=1)]
    polygons: Annotated[list[Coordinate], Field(min_length=3)]
    base_parameters: BasinParameters
    status: Annotated[BasinStatus, Field(default=BasinStatus.draft)]


class BasinCreateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )
    
    uid: uuid.UUID
    name: str