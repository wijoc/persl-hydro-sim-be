from typing import Annotated, Literal
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class BasinFilter(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )

    page: int = Field(default=1, ge=1)
    limit: Annotated[int, Field(ge=1, le=100)] | Literal[-1] = 10
    order: str = "asc"
    order_by: str = "created_at"
    status: str | None = None
    search: str | None = None
    fields: list[str] | None = None
    view: str | None = None
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


class BasinCreate(BaseModel):
    name: str
    description: str | None = None
    country: str
    river_name: str
    center_latitude: Decimal
    center_longitude: Decimal
    area_in_m2: Decimal
    avg_elevation_in_m: Decimal
    slope_percentage: Decimal
    status: str = "active"


class BasinUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    country: str | None = None
    river_name: str | None = None
    center_latitude: Decimal | None = None
    center_longitude: Decimal | None = None
    area_in_m2: Decimal | None = None
    avg_elevation_in_m: Decimal | None = None
    slope_percentage: Decimal | None = None
    status: str | None = None
