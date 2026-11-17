import uuid

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class UserFilter(PaginationRequest):
    order_by: str = "username"


class UserOrganizationAssignRequest(BaseModel):
    """Superadmin only: add an existing user to an organization."""
    model_config = _config

    organization_uid: uuid.UUID
    role_uid: uuid.UUID
