import uuid
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.basins.schemas.basin_responses import BasinOptionResponse
from app.shared.schemas import PaginationResponse, FormattedDatetime


class CalibrationCreateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    uid: uuid.UUID
    name: str
    project_uid: uuid.UUID
    status: str


class ParameterChangeData(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    key: str | None = None
    previous: Decimal
    calibrated: Decimal


class ParameterChangeResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    infiltration_coefficient: ParameterChangeData
    runoff_coefficient: ParameterChangeData
    soil_moisture_capacity: ParameterChangeData
    baseflow_factor: ParameterChangeData
    exposed_surface_factor: ParameterChangeData
    initial_soil_moisture: ParameterChangeData
    initial_groundwater_storage: ParameterChangeData


class CalibrationListResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    uid: uuid.UUID
    name: str
    status: str
    parameter_change: list[ParameterChangeData]