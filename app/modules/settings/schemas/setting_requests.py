from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest
from app.modules.settings.schemas.setting_data import SettingGroup


class SettingFilter(PaginationRequest):
    group: SettingGroup | None = None


class SettingBatchItem(BaseModel):
    """ 1 setting in the batch, key and group can not be changed, value is validated in service against the key definition.
        Upsert : a registered key without row yet is created.
    """
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    key: Annotated[str, Field(min_length = 1, max_length = 100)]
    value: Any = None # typed by key definition, empty -> use hardcoded default
    description: Annotated[str | None, Field(default = None, max_length = 1000)]


class SettingBatchUpdateRequest(BaseModel):
    """ Upsert several settings in 1 request, all or nothing.
        group (optional) : every key must belong to this group, e.g. 1 request per form / group
    """
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    group: SettingGroup | None = None
    settings: Annotated[list[SettingBatchItem], Field(min_length = 1, max_length = 100)]
