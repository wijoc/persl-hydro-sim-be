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
