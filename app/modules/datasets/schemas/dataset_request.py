from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest


class DatasetFilter(PaginationRequest):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True,
    )

    view: str | None = "overview"
    status: str | None = Field(default = None, validation_alias = AliasChoices("status", "status[]"))
    resolution: str | None = Field(default = None, validation_alias = AliasChoices("resolution", "resolution[]"))
    et_source: str | None = Field(default = None, validation_alias = AliasChoices("et_source", "et_source[]"))
    basin: str | None = Field(default = None, validation_alias = AliasChoices("basin", "basin[]", "basin_uid", "basin_uid[]"))