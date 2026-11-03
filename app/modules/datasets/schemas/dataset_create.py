from decimal import Decimal
from enum import Enum
from typing import Annotated
from datetime import date

import uuid

from fastapi import UploadFile

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, field_validator, ValidationInfo
from pydantic.alias_generators import to_camel

from app.modules.datasets.schemas.dataset_data import NormalizationMode, DatasetStatus
from app.modules.datasets.schemas.dataset_data import ETSource
from app.modules.datasets.schemas.dataset_data import InputResolution
from app.modules.datasets.schemas.dataset_timeseries import validate_timeseries_file


class DatasetCreateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        arbitrary_types_allowed = True,
    )

    name: str
    basin_id: uuid.UUID
    start_date: date
    end_date: date
    resolution: str
    normalization_mode: str
    et_source: str
    file: UploadFile | None = None

    @field_validator("resolution")
    @classmethod
    def validate_resolution(cls, v: str) -> str:
        valid_resolutions = [e.value for e in InputResolution]
        if v not in valid_resolutions:
            raise ValueError(f"Invalid resolution. Allowed values: {valid_resolutions}")
        return v

    @field_validator("normalization_mode")
    @classmethod
    def validate_normalization_mode(cls, v: str) -> str:
        valid_modes = [e.value for e in NormalizationMode]
        if v not in valid_modes:
            raise ValueError(f"Invalid normalization mode. Allowed values: {valid_modes}")
        return v

    @field_validator("et_source")
    @classmethod
    def validate_et_source(cls, v: str) -> str:
        valid_sources = [e.value for e in ETSource]
        if v not in valid_sources:
            raise ValueError(f"Invalid et_source. Allowed values: {valid_sources}")
        return v

    @field_validator("file")
    @classmethod
    def validate_file_type(cls, v: UploadFile | None) -> UploadFile | None:
        if v is None or not v.filename:
            return v
        return validate_timeseries_file(v)

    @field_validator("end_date")
    @classmethod
    def validate_date_range(cls, v: date, info: ValidationInfo) -> date:
        start_date = info.data.get("start_date")
        if start_date and v < start_date:
            raise ValueError("endDate must be on or after startDate")
        return v


class DatasetCreateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str

class DatasetValidateResponse(DatasetCreateResponse):
    status: DatasetStatus


class DatasetDuplicateRequest(BaseModel):
    model_config = ConfigDict(
        alias_generator = to_camel,
        populate_by_name = True,
        extra = "forbid",
        str_strip_whitespace = True,
    )

    name: Annotated[str | None, Field(min_length = 1, max_length = 255)] = None
    include_timeseries: bool = False
