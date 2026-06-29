from pydantic import Field, AliasChoices

from app.shared.schemas.pagination_request import PaginationRequest


class BasinFilter(PaginationRequest):
    status: str | None = Field(default=None, validation_alias=AliasChoices("status", "status[]"))
    fields: str | None = Field(default=None, validation_alias=AliasChoices("fields", "fields[]"))
    view: str | None = "overview"
