from pydantic import Field, AliasChoices, BaseModel

from app.shared.schemas.pagination_request import PaginationRequest


class ProjectFilter(PaginationRequest):
    status: str | None = Field(default = None, validation_alias = AliasChoices("status", "status[]"))
    view: str | None = "overview"

class ProjectFilterOptionsRequest(BaseModel):
    type: str | None = Field(default="all")