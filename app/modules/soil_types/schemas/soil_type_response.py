import uuid
from datetime import datetime
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.shared.schemas import PaginationResponse, FormattedDatetime



class SoilTypeResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    uid: uuid.UUID
    name: str
    created_at: FormattedDatetime


class SoilTypeListResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )
    data: list[SoilTypeResponse]
    metadata: PaginationResponse

class SoilTypeOptionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str
