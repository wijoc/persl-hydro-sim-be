from decimal import Decimal
from enum import Enum
from typing import Annotated
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, AliasChoices, ValidationInfo, field_validator
from pydantic.alias_generators import to_camel

from app.modules.projects.schemas.project_data import ProjectStatus, MethodFilter, OutputResolution, HydrologyParameters


class ProjectCreateRequest(HydrologyParameters):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )

    name: Annotated[str, Field(min_length = 1, max_length = 255)]
    is_scenario: Annotated[bool, Field(default = False)]
    parent_project_id: Annotated[uuid.UUID | None, Field(default = None, validate_default = True)]
    resolution: Annotated[str, Field(min_length = 1, max_length = 50)]
    methods: Annotated[list[str], Field(min_length = 1)]
    basin_id: uuid.UUID
    dataset_id: Annotated[uuid.UUID | None, Field(default = None)]
    status: Annotated[ProjectStatus, Field(default = ProjectStatus.DRAFT)]

    @field_validator("resolution")
    @classmethod
    def validate_resolution(cls, value: str) -> str:
        value = value.strip()
        allowed = [r.value for r in OutputResolution]
        if value not in allowed:
            raise ValueError(f"resolution must be one of: {', '.join(allowed)}")
        return value

    @field_validator("methods")
    @classmethod
    def validate_methods(cls, value: list[str]) -> list[str]:
        methods = [m.strip() for m in value]
        allowed = [m.value for m in MethodFilter]
        invalid = [m for m in methods if m not in allowed]
        if invalid:
            raise ValueError(f"invalid method(s): {', '.join(invalid)}. Allowed: {', '.join(allowed)}")
        if len(set(methods)) != len(methods):
            raise ValueError("methods must not contain duplicates")
        return methods

    @field_validator("parent_project_id")
    @classmethod
    def validate_parent_project(cls, value: uuid.UUID | None, info: ValidationInfo) -> uuid.UUID | None:
        if info.data.get("is_scenario") and not value:
            raise ValueError("is required when isScenario is true")
        return value


class ProjectCreateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    uid: uuid.UUID
    name: str
    status: ProjectStatus
    