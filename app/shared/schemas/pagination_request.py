from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class PaginationRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )

    page: int = Field(default=1, ge=1)
    limit: Annotated[int, Field(default=10, ge=1, le=100)] | Literal[-1] = 10
    order: str = "asc"
    order_by: str = "created_at"
    search: str | None = None
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit
