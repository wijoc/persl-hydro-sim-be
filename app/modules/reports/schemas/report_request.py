import base64
import re
import uuid
from enum import Enum
from typing import Annotated, Any

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.shared.schemas.pagination_request import PaginationRequest


class ReportSection(str, Enum):
    # Declaration order is the order sections appear in the report
    SUMMARY = "summary"
    PARAMETER = "parameter"
    PROJECT_STRUCTURE = "projectStructure"
    DISCHARGE_CHART = "dischargeChart"
    DEPENDABLE_FLOW_CHART = "dependableFlowChart"
    REGRESSION_METRIC = "regressionMetric"
    PERIODIC_FLOW_BREAKDOWN_TABLE = "periodicFlowBreakdownTable"
    GIS_MAP = "gisMap"
    RAW_TIMESERIES_DATA = "rawTimeseriesData"


class ReportFormat(str, Enum):
    PDF = "pdf"
    CSV = "csv" # zip, one csv file per section
    XLSX = "xlsx" # one sheet per section
    JSON = "json"


# Map snapshot upload limit
MAP_IMAGE_MAX_BYTES = 5 * 1024 * 1024
_MAP_IMAGE_SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


def map_image_data_url(file: UploadFile) -> str:
    """Uploaded map snapshot as a data URL for the pdf template; ValueError when it is too large or not a PNG / JPEG."""
    file.file.seek(0)
    # One byte over the limit is enough to know it is too large, without reading a huge upload into memory
    image = file.file.read(MAP_IMAGE_MAX_BYTES + 1)
    if len(image) > MAP_IMAGE_MAX_BYTES:
        raise ValueError(f"must not exceed {MAP_IMAGE_MAX_BYTES // (1024 * 1024)} MB")
    # Trust the file signature, not the declared content type or file name
    mime_type = next((mime for signature, mime in _MAP_IMAGE_SIGNATURES.items() if image.startswith(signature)), None)
    if not mime_type:
        raise ValueError("must be a PNG or JPEG image")
    return f"data:{mime_type};base64,{base64.b64encode(image).decode('ascii')}"


# `sections[]` and `sections[0]`, `sections[1]`, ... form keys
_INDEXED_SECTIONS = re.compile(r"sections\[\d*\]")


class ReportFilter(PaginationRequest):
    # Newest first; order, order_by and search of PaginationRequest are not used
    project_id: uuid.UUID


class ReportCreateRequest(BaseModel):
    """multipart/form-data: plain fields, sections repeated once per value, mapImage as a file."""
    model_config = ConfigDict(
        alias_generator = to_camel,
        populate_by_name = True,
    )

    project_id: uuid.UUID

    # Empty or missing -> "Simulation <completed time>" of the latest completed baseline simulation (report_service._default_name)
    report_name: Annotated[str | None, Field(default = None, max_length = 255)]
    sections: Annotated[list[ReportSection], Field(min_length = 1)]
    format: ReportFormat

    # Leaflet snapshot from the client, a PNG or JPEG file. Required for a pdf with gisMap
    # Declared after sections and format so its validator can read them
    map_image: Annotated[UploadFile | None, Field(default = None, validate_default = True)]

    @model_validator(mode = "before")
    @classmethod
    def collect_sections(cls, data: Any) -> Any:
        """Accept the array styles form libraries send: `sections` repeated, `sections[]`, or `sections[0]`, `sections[1]`, ..."""
        if not isinstance(data, dict):
            return data
        indexed = [key for key in data if isinstance(key, str) and _INDEXED_SECTIONS.fullmatch(key)]
        if not indexed:
            return data
        data = dict(data)
        sections = data.get("sections", [])
        sections = list(sections) if isinstance(sections, (list, tuple)) else [sections]
        for key in indexed:
            value = data.pop(key)
            sections.extend(value if isinstance(value, (list, tuple)) else [value])
        # Order is fixed by validate_sections, so the index itself doesn't matter
        data["sections"] = sections
        return data

    @field_validator("report_name")
    @classmethod
    def validate_report_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None

    @field_validator("sections")
    @classmethod
    def validate_sections(cls, value: list[ReportSection]) -> list[ReportSection]:
        # Fixed report order, duplicates dropped
        return [section for section in ReportSection if section in value]

    @field_validator("map_image")
    @classmethod
    def validate_map_image(cls, value: UploadFile | None, info: ValidationInfo) -> UploadFile | None:
        needs_image = info.data.get("format") == ReportFormat.PDF and ReportSection.GIS_MAP in (info.data.get("sections") or [])
        # A form sent without choosing a file has a part with an empty file name
        if value is None or not value.filename:
            if needs_image:
                raise ValueError("is required for a pdf report with the gisMap section")
            return None
        if not needs_image:
            return None
        # Checked here so a bad image is a 422 on mapImage; the service reads it again for the template
        map_image_data_url(value)
        return value
