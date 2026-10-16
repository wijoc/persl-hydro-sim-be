import uuid

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.modules.simulations.schemas.simulation_data import ComparisonMethod


"""
    Required fields depends on comparisonMethod:
        - empty / betweensimulations : simulationUids
        - betweenmethod              : projectUid
        - betweenprojects            : projectUids
        - betweenprojectcalibration  : projectUid, calibrationUid
"""
class SimulationCompareFilter(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True
    )

    # Must stay the first field, the conditional validators below read it from info.data
    comparison_method: ComparisonMethod | None = Field(
        default = None,
        description = "Case-insensitive. Empty or betweensimulations compares the given simulationUids as-is."
    )
    simulation_uids: list[uuid.UUID] | None = Field(
        default = None,
        max_length = 2,
        description = "Required when comparisonMethod is empty or betweensimulations. Max 2, comma-separated or repeated (simulationUids[] also accepted). Simulations must be completed."
    )
    project_uid: uuid.UUID | None = Field(
        default = None,
        description = "Required for betweenmethod and betweenprojectcalibration."
    )
    calibration_uid: uuid.UUID | None = Field(
        default = None,
        description = "Required for betweenprojectcalibration. Must belong to projectUid."
    )
    project_uids: list[uuid.UUID] | None = Field(
        default = None,
        max_length = 2,
        description = "Required for betweenprojects. Max 2, comma-separated or repeated (projectUids[] also accepted)."
    )

    # Force fill missing params under their alias so the conditional validators will always run
    # and their errors are key by the query name, example :
    # "query.simulationUids", not "query.simulation_uids")
    @model_validator(mode = "before")
    @classmethod
    def fill_missing_params(cls, data):
        if isinstance(data, dict):
            data = cls._merge_list_params(dict(data))
            for name, field in cls.model_fields.items():
                if name not in data and field.alias not in data:
                    data[field.alias] = None
        return data

    # Handle extraction for each spelling to suppor multiple query params send by client-side
    # and merge into its alias before validation, so required / max length checks see all values:
    # - projectUids=a,b | projectUids=a&projectUids=b | projectUids[]=a&projectUids[]=b | project_uids=a | project_uids[]=a
    # FastAPI only extracts the alias, other keys arrive here untouched (str for one value, list for repeated)
    @classmethod
    def _merge_list_params(cls, data: dict) -> dict:
        for name in ("simulation_uids", "project_uids"):
            alias = cls.model_fields[name].alias
            keys = [key for key in (alias, f"{alias}[]", name, f"{name}[]") if key in data]
            if not keys:
                continue

            values = []
            for key in keys:
                value = data.pop(key)
                if value is not None:
                    values.extend(value if isinstance(value, list) else [value])
            data[alias] = values or None
        return data

    @field_validator("comparison_method", mode = "before")
    @classmethod
    def normalize_comparison_method(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()   # lowercase for case-insensitive comparison
            return value or None
        return value

    # Split comma separated values and remove duplicates
    # list params are already merged via fill_missing_params
    @field_validator("simulation_uids", "project_uids", mode = "before")
    @classmethod
    def split_comma_separated(cls, value):
        if value is None:
            return None
        items = value if isinstance(value, list) else [value]
        uids = [part.strip() for item in items for part in str(item).split(",") if part.strip()]
        return list(dict.fromkeys(uids)) or None

    # Field level (not model level) so the error is keyed by the missing field, e.g. "query.simulationUids"
    @field_validator("simulation_uids")
    @classmethod
    def require_simulation_uids(cls, value, info: ValidationInfo):
        if not value and "comparison_method" in info.data and info.data["comparison_method"] in (None, ComparisonMethod.BETWEEN_SIMULATIONS):
            raise ValueError("simulationUids is required when comparisonMethod is empty or betweensimulations")
        return value

    @field_validator("project_uid")
    @classmethod
    def require_project_uid(cls, value, info: ValidationInfo):
        method = info.data.get("comparison_method")
        if not value and method in (ComparisonMethod.BETWEEN_METHOD, ComparisonMethod.BETWEEN_PROJECT_CALIBRATION):
            raise ValueError(f"projectUid is required for {method.value}")
        return value

    @field_validator("calibration_uid")
    @classmethod
    def require_calibration_uid(cls, value, info: ValidationInfo):
        if not value and info.data.get("comparison_method") == ComparisonMethod.BETWEEN_PROJECT_CALIBRATION:
            raise ValueError("calibrationUid is required for betweenprojectcalibration")
        return value

    @field_validator("project_uids")
    @classmethod
    def require_project_uids(cls, value, info: ValidationInfo):
        if not value and info.data.get("comparison_method") == ComparisonMethod.BETWEEN_PROJECTS:
            raise ValueError("projectUids is required for betweenprojects")
        return value
