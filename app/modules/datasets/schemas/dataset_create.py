from decimal import Decimal
from enum import Enum
from typing import Annotated
from datetime import date

import uuid

from fastapi import UploadFile

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, field_validator, ValidationInfo
from pydantic.alias_generators import to_camel

from app.core.message_i18n import message
from app.shared.schemas.patch_request import PatchRequest
from app.modules.datasets.schemas.dataset_data import NormalizationMode, DatasetStatus, MAX_DATASET_YEARS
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

    # Whole calendar years per dataset, see is_whole_years_range; checked per field so the error lands on the wrong date
    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, v: date) -> date:
        if (v.month, v.day) != (1, 1):
            raise ValueError(message("datasets.start_date_not_year_start"))
        return v

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, v: date, info: ValidationInfo) -> date:
        if (v.month, v.day) != (12, 31):
            raise ValueError(message("datasets.end_date_not_year_end"))
        start_date = info.data.get("start_date")
        if start_date and not 1 <= v.year - start_date.year + 1 <= MAX_DATASET_YEARS:
            raise ValueError(message("datasets.date_range_years").format(max = MAX_DATASET_YEARS))
        return v


# uid + name of the dataset an action touched; shared by duplicate, timeseries writes, validate and edit
class DatasetBaseResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str

class DatasetCreateResponse(DatasetBaseResponse):
    # True when a timeseries file was sent and stored with the dataset. The dataset is still a draft:
    # the client calls validate next (automatic mode), which queues it or reports missing/invalid rows
    file_uploaded: bool = False

class DatasetValidateResponse(DatasetBaseResponse):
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


class DatasetUpdateRequest(PatchRequest):
    """PATCH body, merge patch (see PatchRequest): absent = unchanged. Same names and validators as create.

    No field can be cleared, so null is rejected (422). Which of these fields are applied depends on
    the dataset status, see DatasetService.EDITABLE_FIELDS; a field the status doesn't allow is ignored.
    """

    name: Annotated[str, Field(min_length = 1, max_length = 255)] = None
    basin_id: uuid.UUID = None
    start_date: date = None
    end_date: date = None
    resolution: str = None
    normalization_mode: str = None
    et_source: str = None

    # Reuse the create validators (they only run on a sent value)
    @field_validator("resolution", "normalization_mode", "et_source", "start_date")
    @classmethod
    def validate_like_create(cls, v, info: ValidationInfo):
        return getattr(DatasetCreateRequest, f"validate_{info.field_name}")(v)

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, v: date, info: ValidationInfo) -> date:
        # The year span is checked in the service, where a missing start date falls back to the stored one
        if (v.month, v.day) != (12, 31):
            raise ValueError(message("datasets.end_date_not_year_end"))
        return v


class DatasetUpdateResponse(DatasetValidateResponse):
    pass
