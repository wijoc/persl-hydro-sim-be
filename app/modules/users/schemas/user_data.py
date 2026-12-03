import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)
Username = Annotated[str, Field(min_length = 3, max_length = 100, pattern = r"^[A-Za-z0-9_.\-]+$")]
Password = Annotated[str, Field(min_length = 8, max_length = 128)]
FullName = Annotated[str | None, Field(default = None, max_length = 255)]


class RoleSummary(BaseModel):
    model_config = _config

    uid: uuid.UUID
    name: str
