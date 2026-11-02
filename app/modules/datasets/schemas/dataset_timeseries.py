from decimal import Decimal
from typing import Literal

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from pydantic.alias_generators import to_camel


TIMESERIES_FILE_MIMES = (
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
TIMESERIES_FILE_EXTENSIONS = (".csv", ".xls", ".xlsx")


def validate_timeseries_file(file: UploadFile) -> UploadFile:
    """File checks shared by dataset create and timeseries upload"""
    if file.content_type not in TIMESERIES_FILE_MIMES:
        raise ValueError("Invalid file type. Only CSV and Excel files are allowed.")
    if not file.filename.endswith(TIMESERIES_FILE_EXTENSIONS):
        raise ValueError("File must have a .csv, .xls, or .xlsx extension.")
    return file


class DatasetTimeseriesUploadRequest(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed = True)

    file: UploadFile

    @field_validator("file")
    @classmethod
    def validate_file_type(cls, v: UploadFile) -> UploadFile:
        if not v.filename:
            raise ValueError("file is required")
        return validate_timeseries_file(v)


class PenmanMetricInput(BaseModel):
    """One Penman climate metric, given either as an average or as a min / max pair"""
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    mode: Literal["avg", "min_max"]
    avg: Decimal | None = None
    min: Decimal | None = None
    max: Decimal | None = None

    @model_validator(mode="after")
    def validate_mode_requirements(self) -> "PenmanMetricInput":
        if self.mode == "avg":
            if self.avg is None:
                raise ValueError("avg is required when mode is 'avg'")
        elif self.mode == "min_max":
            if self.min is None or self.max is None:
                raise ValueError("min and max are required when mode is 'min_max'")
        return self


class PenmanDataInput(BaseModel):
    """Climate data for Penman ET, mirroring the upload file columns and its required checks"""
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    temperature: PenmanMetricInput
    humidity: PenmanMetricInput
    wind_speed: PenmanMetricInput
    pressure: PenmanMetricInput
    # Radiation source: at least one of the three is required
    solar_radiation: PenmanMetricInput | None = None
    sunlight_fraction: PenmanMetricInput | None = None
    sunshine_hours: PenmanMetricInput | None = None
    wind_speed_height: Decimal | None = None

    @model_validator(mode="after")
    def validate_radiation_source(self) -> "PenmanDataInput":
        if self.solar_radiation is None and self.sunlight_fraction is None and self.sunshine_hours is None:
            raise ValueError("one of solarRadiation, sunlightFraction or sunshineHours is required")
        return self


class DatasetTimeseriesInputRowRequest(BaseModel):
    """Requirements that depend on the dataset (resolution, ET source) are checked in the service"""
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    date: str
    period_index: int | None = None
    rainy_days: int | None = None
    rainfall_in_mm: Decimal | None = None
    observed_discharge: Decimal | None = None
    evapotranspiration_in_mm: Decimal | None = None
    penman: PenmanDataInput | None = None
