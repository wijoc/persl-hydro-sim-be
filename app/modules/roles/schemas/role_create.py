import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class RoleCreateRequest(BaseModel):
    model_config = _config

    name: Annotated[str, Field(min_length = 1, max_length = 50)]
    description: Annotated[str | None, Field(default = None, max_length = 1000)]
    permission_uids: list[uuid.UUID] = []
