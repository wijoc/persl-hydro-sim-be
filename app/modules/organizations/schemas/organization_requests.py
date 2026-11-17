from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class OrganizationFilter(PaginationRequest):
    # "option" returns every organization (no paging), for dropdowns
    view: str | None = "overview"


class OrganizationRequest(BaseModel):
    model_config = _config

    name: Annotated[str, Field(min_length = 1, max_length = 100)]
