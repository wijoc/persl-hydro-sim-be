import uuid

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class PermissionResponse(BaseModel):
    model_config = _config

    uid: uuid.UUID
    name: str
    description: str | None
    only_superadmin_grant: bool


class RoleResponse(BaseModel):
    model_config = _config

    uid: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    permissions: list[PermissionResponse]
    member_count: int
