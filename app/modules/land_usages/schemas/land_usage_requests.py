from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest


class LandUsageFilter(PaginationRequest):
    view: str | None = "overview"


class LandUsageCreateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    name: Annotated[str, Field(min_length = 1, max_length = 255)]


class LandUsageUpdateRequest(LandUsageCreateRequest):
    pass
