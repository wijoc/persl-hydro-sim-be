import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationInfo, field_validator
from pydantic.alias_generators import to_camel

from app.modules.users.schemas import Password, FullName

_config = ConfigDict(
    from_attributes = True,
    alias_generator = to_camel,
    populate_by_name = True
)


class LoginRequest(BaseModel):
    model_config = _config

    # Username or email
    login: Annotated[str, Field(min_length = 1, max_length = 255)]
    password: Annotated[str, Field(min_length = 1, max_length = 128)]


class SwitchOrganizationRequest(BaseModel):
    model_config = _config

    # Null is only accepted for a superadmin : view all organizations
    organization_uid: uuid.UUID | None


class RefreshRequest(BaseModel):
    """Body of /auth/refresh and /auth/logout."""
    model_config = _config

    refresh_token: Annotated[str, Field(min_length = 1, max_length = 4096)]


class UpdateMeRequest(BaseModel):
    model_config = _config

    full_name: FullName
    # The picture has its own endpoints (PUT / DELETE /auth/me/picture): it is a file, not a field


class ChangePasswordRequest(BaseModel):
    """Logged in: the current password proves it's really the account owner at the keyboard."""
    model_config = _config

    current_password: Annotated[str, Field(min_length = 1, max_length = 128)]
    new_password: Password
    new_password_confirmation: Annotated[str, Field(max_length = 128)]

    @field_validator("new_password_confirmation")
    @classmethod
    def validate_confirmation(cls, value: str, info: ValidationInfo) -> str:
        if "new_password" in info.data and value != info.data["new_password"]:
            raise ValueError("does not match newPassword")

        return value


class ForgotPasswordRequest(BaseModel):
    model_config = _config

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = _config

    token: Annotated[str, Field(min_length = 1, max_length = 255)]
    new_password: Password
