import uuid
from datetime import datetime
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.shared.schemas import PaginationResponse
from app.modules.basins.schemas.basin_data import *


class BasinResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    name: str
    area_in_m2: Decimal
    country: str
    region: str
    status: str
    last_updated_at: datetime | None = None
    project_count: int

class BasinListResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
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
    river_length: Decimal | None = None
    area_in_m2: Decimal
    avg_elevation_in_m: Decimal
    slope_percentage: Decimal
    created_at: datetime
    last_updated_at: datetime | None = None
    center_coordinate: BasinCenterCoordinate
    parameters: BasinParameters
    land_usages: list[BasinLandUsages]
    soil_types: list[BasinSoilTypes]
    polygons: list[Coordinate]

class BasinOptionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    uid: uuid.UUID
    name: str