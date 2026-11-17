import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.modules.users.schemas import Password, FullName

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class LoginRequest(BaseModel):
    model_config = _config

    # Username or email
    login: Annotated[str, Field(min_length = 1, max_length = 255)]
    password: Annotated[str, Field(min_length = 1, max_length = 128)]


class SwitchOrganizationRequest(BaseModel):
    model_config = _config

    # Null is only accepted for a superadmin: view all organizations
    organization_uid: uuid.UUID | None


class RefreshRequest(BaseModel):
    """Body of /auth/refresh and /auth/logout."""
    model_config = _config

    refresh_token: Annotated[str, Field(min_length = 1, max_length = 4096)]


class UpdateMeRequest(BaseModel):
    model_config = _config

    full_name: FullName
    picture_id: Annotated[str | None, Field(default = None, max_length = 255)]
    # Changing the password requires the current one
    current_password: Annotated[str | None, Field(default = None, max_length = 128)]
    new_password: Password | None = None
