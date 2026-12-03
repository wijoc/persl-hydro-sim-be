import uuid

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.shared.schemas import FormattedDatetime


class ReportResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True,
    )

    uid: uuid.UUID
    project_uid: uuid.UUID
    simulation_uid: uuid.UUID | None = None
    name: str
    format: str = Field(validation_alias = "file_format")
    sections: list[str]
    file_size: int # bytes
    created_at: FormattedDatetime

    # Download with GET /reports/{uid}/download until this time, 410 after
    expires_at: FormattedDatetime
