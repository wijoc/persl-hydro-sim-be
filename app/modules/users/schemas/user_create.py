import uuid

from pydantic import BaseModel, ConfigDict, EmailStr
from pydantic.alias_generators import to_camel

from app.modules.users.schemas.user_data import Username, Password, FullName

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class UserCreateRequest(BaseModel):
    """New account, added to the active organization with `role_uid`."""
    model_config = _config

    username: Username
    email: EmailStr
    password: Password
    full_name: FullName
    role_uid: uuid.UUID
    send_email: bool = False
