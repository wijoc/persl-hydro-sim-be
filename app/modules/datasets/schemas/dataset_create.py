from decimal import Decimal
from enum import Enum
from typing import Annotated
from datetime import datetime

import uuid

from fastapi import UploadFile

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, field_validator
from pydantic.alias_generators import to_camel

from app.modules.datasets.schemas.dataset_enums import NormalizationMode
from app.modules.datasets.schemas.dataset_enums import ETSource


class DatasetCreateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
        arbitrary_types_allowed = True,
    )

    name: str
    basin_id: uuid.UUID
    start_date: str
    end_date: str
    resolution: str
    normalization_mode: str
    et_source: str
    file: UploadFile | None = None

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
            
        allowed_mimes = [
            "text/csv", 
            "application/vnd.ms-excel", 
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ]
        
        if v.content_type not in allowed_mimes:
            raise ValueError("Invalid file type. Only CSV and Excel files are allowed.")
            
        if not v.filename.endswith(('.csv', '.xls', '.xlsx')):
            raise ValueError("File must have a .csv, .xls, or .xlsx extension.")
            
        return v
    

class DatasetCreateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    name: str