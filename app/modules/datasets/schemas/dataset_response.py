import uuid
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.basins.schemas.basin_responses import BasinOptionResponse
from app.shared.schemas import PaginationResponse, FormattedDatetime
from app.modules.datasets.schemas.dataset_data import ETSource, InputResolution, DatasetStatus


class DateRange(BaseModel):
    start: FormattedDatetime
    end: FormattedDatetime


class DatasetBasinResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True
    )

    uid: uuid.UUID
    name: str


class DatasetTimeseriesResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True
    )

    date: FormattedDatetime
    rainfall: Decimal
    et: Decimal | None = None
    temperature: Decimal
    observed_discharge: Decimal | None = None
    status: str
    

class DatasetResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True
    )

    uid: uuid.UUID
    name: str
    et_source: ETSource
    date_range: DateRange
    resolution: InputResolution
    status: DatasetStatus
    basin: DatasetBasinResponse | None = None
    

class DatasetDetailResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True
    )

    uid: uuid.UUID
    name: str
    et_source: ETSource
    date_range: DateRange
    resolution: InputResolution
    status: DatasetStatus
    basin: DatasetBasinResponse
    timeseries: list[DatasetTimeseriesResponse]
