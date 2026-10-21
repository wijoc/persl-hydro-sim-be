import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.shared.schemas import FormattedDatetime


class SettingResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    group: str
    key: str
    value: Any = None # typed by key definition
    default_value: Any = None # hardcoded fallback used when value is empty
    description: str | None = None
    # created_at: FormattedDatetime
    # updated_at: FormattedDatetime | None = None
