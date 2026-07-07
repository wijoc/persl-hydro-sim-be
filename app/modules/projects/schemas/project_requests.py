from pydantic import Field, AliasChoices

from app.shared.schemas.pagination_request import PaginationRequest


class ProjectFilter(PaginationRequest):
    status: str | None = Field(default = None, validation_alias = AliasChoices("status", "status[]"))
    view: str | None = "overview"
        