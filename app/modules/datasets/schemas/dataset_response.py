import uuid
from decimal import Decimal
from numbers import Number

from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.basins.schemas.basin_responses import BasinOptionResponse
from app.shared.schemas import PaginationResponse, FormattedDatetime, FormattedDate
from app.modules.datasets.schemas.dataset_data import ETSource, InputResolution, DatasetStatus, NormalizationMode


class DateRange(BaseModel):
    start: FormattedDate
    end: FormattedDate


class MetricState(BaseModel):
    min: Decimal | None = None
    max: Decimal | None = None
    avg: Decimal | None = None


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

    uid: uuid.UUID | None = None
    date: FormattedDatetime
    rainfall_in_mm: Decimal | None = None
    evapotranspiration_in_mm: Decimal | None = None
    temperature: MetricState | None = None
    humidity: MetricState | None = None
    wind_speed: MetricState | None = None
    pressure: MetricState | None = None
    solar_radiation: Decimal | None = None
    sunlight_fraction: Decimal | None = None
    sun_shine_hours: Decimal | None = None
    observed_discharge_q: Decimal | None = None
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
    normalization_mode: NormalizationMode
    status: DatasetStatus
    basin: DatasetBasinResponse | None = None
    project_count: int = 0


class NormalizedDataRecordResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True
    )
    date: FormattedDatetime
    period_index: int
    resolution: str
    rainy_days: int
    rainfall_in_mm: Decimal | None = None
    evapotranspiration_in_mm: Decimal | None = None
    solar_radiation: Decimal | None = None
    sunlight_fraction: Decimal | None = None
    sun_shine_hours: Decimal | None = None
    observed_discharge_q: Decimal | None = None
    total_days: int


class NormalizedDataResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True
    )
    monthly: list[NormalizedDataRecordResponse]
    biweekly: list[NormalizedDataRecordResponse] | None = None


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
    normalization_mode: NormalizationMode
    status: DatasetStatus
    basin: DatasetBasinResponse
    timeseries: list[DatasetTimeseriesResponse]
    normalized: NormalizedDataResponse | None = None

class DatasetSummaryResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    total_datasets: int
    total_ready_to_use: int
    total_validating: int
    total_normalizing: int
    total_datasets_with_project: int
