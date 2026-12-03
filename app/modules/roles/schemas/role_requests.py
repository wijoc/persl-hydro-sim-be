import uuid
from app.shared.schemas.pagination_request import Limit, PaginationRequest


class RoleFilter(PaginationRequest):
    # -1 (every role, no paging) by default: an organization has few roles
    limit: Limit = -1
    order_by: str = "name"
    # Superadmin only: roles of this organization instead of the active one
    organization_uid: uuid.UUID | None = None
