from decimal import Decimal
from enum import Enum
from numbers import Number
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices

from pydantic.alias_generators import to_camel


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    WAITING_DATASET = "waiting_dataset"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"

class MethodFilter(str, Enum):
    FJ_MOCK = "fj-mock"
    NRECA = "nreca"

class OutputResolution(str, Enum):
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
