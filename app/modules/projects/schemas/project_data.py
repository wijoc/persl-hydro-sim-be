from decimal import Decimal
from enum import Enum
from numbers import Number
from typing import Annotated
import uuid

from pydantic import BaseModel, ConfigDict, Field, AliasChoices

from pydantic.alias_generators import to_camel


class ProjectStatus(str, Enum):
    draft = "draft"
    waiting_dataset = "waiting_dataset"
    ready = "ready"
    running = "running"
    completed = "completed"
    failed = "failed"
    archived = "archived"
