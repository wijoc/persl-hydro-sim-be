from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.modules.projects.schemas.project_data import HydrologyParameters
from app.shared.schemas.pagination_request import PaginationRequest


class CalibrationCreateRequest(HydrologyParameters):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )


class CalibrationFilter(PaginationRequest):
    pass