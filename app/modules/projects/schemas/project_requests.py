from pydantic import Field, AliasChoices, BaseModel

from app.shared.schemas.pagination_request import PaginationRequest


class ProjectFilter(PaginationRequest):
    status: str | None = Field(default = None, validation_alias = AliasChoices("status", "status[]"))
    view: str | None = "overview"
    basin: str | None = Field(default = None, validation_alias = AliasChoices("basin", "basin[]", "basin_uid", "basin_uid[]"))

class ProjectFilterOptionsRequest(BaseModel):
    type: str | None = Field(default="all")