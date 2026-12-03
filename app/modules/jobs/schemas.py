from datetime import datetime
from enum import Enum
import uuid

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.core.task_manager import WorkerStatus, JobType


class JobResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True
    )

    job_id: uuid.UUID
    job_type: str
    target_uid: uuid.UUID
    status: WorkerStatus
    started_at: datetime
    completed_at: datetime | None = None
    error: str | None = None


class StartJobRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True
    )

    job_type: JobType
    target_uid: uuid.UUID
