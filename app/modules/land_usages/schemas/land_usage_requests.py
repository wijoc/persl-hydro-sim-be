from pydantic import Field, AliasChoices

from app.shared.schemas.pagination_request import PaginationRequest


class LandUsageFilter(PaginationRequest):
    view: str | None = "overview"
