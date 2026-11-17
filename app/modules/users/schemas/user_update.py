import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel

from app.modules.users.schemas.user_data import Username, Password, FullName

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class UserRoleUpdateRequest(BaseModel):
    model_config = _config

    role_uid: uuid.UUID


class UserProfileUpdateRequest(BaseModel):
    """Superadmin only: edit any account."""
    model_config = _config

    username: Username | None = None
    email: EmailStr | None = None
    password: Password | None = None
    full_name: FullName
    picture_id: Annotated[str | None, Field(default = None, max_length = 255)]
    is_superadmin: bool | None = None
