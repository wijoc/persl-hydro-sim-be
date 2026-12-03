import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

_config = ConfigDict(from_attributes = True, alias_generator = to_camel, populate_by_name = True)


class OrganizationResponse(BaseModel):
    model_config = _config

    uid: uuid.UUID
    name: str
