import uuid

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class UserFilter(PaginationRequest):
    order_by: str = "username"
    # Superadmin only: members of this organization instead of the active one
    organization_uid: uuid.UUID | None = None
    # Superadmin only: every account, whatever the active organization
    all_accounts: bool = False


class UserOrganizationAssignRequest(BaseModel):
    """Superadmin only: add an existing user to an organization."""
    model_config = _config

    organization_uid: uuid.UUID
    role_uid: uuid.UUID
