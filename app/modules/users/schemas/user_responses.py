import uuid
from datetime import datetime

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, computed_field
from pydantic.alias_generators import to_camel

from app.modules.users import user_picture
from app.modules.users.schemas.user_data import RoleSummary

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class UserResponse(BaseModel):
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
    # Role in the active organization, empty when listing every user as superadmin
    role: RoleSummary | None = None
    created_at: datetime
