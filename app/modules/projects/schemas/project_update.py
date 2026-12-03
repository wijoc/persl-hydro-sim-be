from decimal import Decimal
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator
from pydantic.alias_generators import to_camel

from app.modules.projects.schemas.project_create import ProjectCreateRequest
from app.shared.schemas.patch_request import PatchRequest
from app.modules.projects.schemas.project_data import (
    ProjectStatus, Fraction, InitialStorage, EtConstant, NonNegativeEtConstant, PsychrometricConstant
)


class ProjectUpdateRequest(PatchRequest):
    """PATCH body, merge patch (see PatchRequest): absent = unchanged, null = clear. Same names and checks as create.

    `status` isn't a field (422): the server sets it. Clearable: `datasetId` (unlink -> draft),
    `parentProjectId`, and the ET constants (null = back to the basin default). Every other field rejects null.
    Checks that depend on stored values (basin / dataset / parent, soil moisture vs capacity)
    run in the service on the resulting project.
    """
    # Not clearable: null -> 422
    name: Annotated[str, Field(min_length = 1, max_length = 255)] = None
    is_scenario: bool = None
    resolution: str = None
    methods: Annotated[list[str], Field(min_length = 1)] = None
    basin_id: uuid.UUID = None
    infiltration_coefficient: Fraction = None
    runoff_coefficient: Fraction = None
    soil_moisture_capacity: Annotated[Decimal, Field(gt = 0, max_digits = 10, decimal_places = 2)] = None
    baseflow_factor: Fraction = None
    exposed_surface_factor: Fraction = None
    initial_soil_moisture: InitialStorage = None
    initial_groundwater_storage: InitialStorage = None

    # Clearable
    parent_project_id: uuid.UUID | None = None
    dataset_id: uuid.UUID | None = None
    soil_heat_flux_density: EtConstant | None = None
    shortcut_constant: PsychrometricConstant | None = None
    correction_factor: NonNegativeEtConstant | None = None
    aerodynamic_roughness_multiplier: NonNegativeEtConstant | None = None
    static_buoyancy_constant: NonNegativeEtConstant | None = None
    wind_sensitivity_scaling_factor: NonNegativeEtConstant | None = None
    angstrom_regression_constant: Fraction | None = None
    albedo: Fraction | None = None

    # Reuse the create validators (they only run on a sent value)
    @field_validator("resolution", "methods")
    @classmethod
    def validate_like_create(cls, v, info: ValidationInfo):
        return getattr(ProjectCreateRequest, f"validate_{info.field_name}")(v)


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
