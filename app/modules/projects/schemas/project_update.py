from decimal import Decimal
from enum import Enum
from typing import Annotated
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from pydantic.alias_generators import to_camel

from app.modules.projects.schemas.project_data import ProjectStatus


class ProjectUpdateRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )

    name: Annotated[str, Field(min_length = 1, max_length = 255)]
    is_scenario: Annotated[bool, Field(default = False)]
    parent_project_id: Annotated[uuid.UUID | None, Field(default = None)]
    resolution: Annotated[str, Field(min_length = 1, max_length = 50)]
    methods: Annotated[list[str], Field(default_factory = list)]
    basin_id: uuid.UUID
    infiltration_coefficient: Annotated[Decimal, Field(ge = 0)]
    runoff_coefficient: Annotated[Decimal, Field(ge = 0, le = 1)]
    soil_moisture_capacity: Annotated[Decimal, Field(ge = 0)]
    baseflow_factor: Annotated[Decimal, Field(ge = 0)]
    exposed_surface_factor: Annotated[Decimal, Field(ge = 0, le = 1)]
    initial_soil_moisture: Annotated[Decimal, Field(ge = 0)]
    initial_groundwater_storage: Annotated[Decimal, Field(ge = 0)]
    dataset_id: Annotated[uuid.UUID | None, Field(default = None)]
    status: Annotated[ProjectStatus, Field(default = ProjectStatus.draft)]


class ProjectUpdateResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True, 
        alias_generator = to_camel,
        populate_by_name = True, 
        coerce_numbers_to_str = True
    )
    
    uid: uuid.UUID
    name: str
    status: ProjectStatus
    