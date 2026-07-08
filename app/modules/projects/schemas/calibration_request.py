from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest


class CalibrationCreateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )

    infiltration_coefficient: Annotated[Decimal, Field(ge = 0)]
    runoff_coefficient: Annotated[Decimal, Field(ge = 0, le = 1)]
    soil_moisture_capacity: Annotated[Decimal, Field(ge = 0)]
    baseflow_factor: Annotated[Decimal, Field(ge = 0)]
    exposed_surface_factor: Annotated[Decimal, Field(ge = 0, le = 1)]
    initial_soil_moisture: Annotated[Decimal, Field(ge = 0)]
    initial_groundwater_storage: Annotated[Decimal, Field(ge = 0)]
    

class CalibrationFilter(PaginationRequest):
    pass