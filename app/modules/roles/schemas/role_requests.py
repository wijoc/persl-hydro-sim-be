import uuid
from typing import Annotated, Literal

from pydantic import Field

from app.shared.schemas.pagination_request import PaginationRequest


class RoleFilter(PaginationRequest):
    # -1 (every role, no paging) by default: an organization has few roles
    limit: Annotated[int, Field(ge = 1, le = 100)] | Literal[-1] = -1
    order_by: str = "name"
    # Superadmin only: roles of this organization instead of the active one
    organization_uid: uuid.UUID | None = None
