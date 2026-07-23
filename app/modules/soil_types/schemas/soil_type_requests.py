from pydantic import Field, AliasChoices

from app.shared.schemas.pagination_request import PaginationRequest


class SoilTypeFilter(PaginationRequest):
    view: str | None = "overview"
