import uuid

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, computed_field
from pydantic.alias_generators import to_camel

from app.modules.users import user_picture
from app.modules.users.schemas import RoleSummary

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


SUPERADMIN_ROLE_NAME = "superadmin"
# Superadmin is an account flag, not a role row: it gets the nil UUID, which no real (uuid7) role can have
SUPERADMIN_ROLE_UID = uuid.UUID(int = 0)


class SessionRole(BaseModel):
    model_config = _config

    # SUPERADMIN_ROLE_UID (00000000-...) for "superadmin"
    uid: uuid.UUID
    name: str


class SessionUser(BaseModel):
    """The logged-in user. `role` is "superadmin" for a superadmin, otherwise the role in the active organization."""
    model_config = _config

    uid: uuid.UUID
    username: str
    email: str
    full_name: str | None
    picture_id: Annotated[str | None, Field(exclude = True)]

    @computed_field
    @property
    def picture_url(self) -> str | None:
        """Relative to the API host, e.g. /storage/pictures/<id>.webp"""
        return user_picture.url_of(self.picture_id)

    is_superadmin: bool
    role: SessionRole | None = None


class OrganizationMembership(BaseModel):
    model_config = _config

    uid: uuid.UUID
    name: str
    role: RoleSummary | None


class SessionResponse(BaseModel):
    """Who is logged in, where, and what they may do. Permissions are informational for the UI;
    the API re-checks them from the database on every request."""
    model_config = _config

    user: SessionUser
    organization: OrganizationMembership | None
    permissions: list[str]
    organizations: list[OrganizationMembership] # Organizations the user can switch to


class TokenResponse(SessionResponse):
    access_token: str
    token_type: str = "bearer"
    expires_in: int # Seconds until the access token expires
    refresh_token: str # Exchange at /auth/refresh for a new pair; single use
    refresh_expires_in: int # Seconds until the access token expires
