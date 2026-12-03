from typing import Any

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class PatchRequest(BaseModel):
    """Base for PATCH bodies, JSON Merge Patch semantics (RFC 7396).

    - key absent: not sent, value unchanged
    - key null:   clear the value; only for fields typed `X | None`
    - key value:  set it

    A field that can't be cleared is typed without `| None` and given `= None` as default: absent passes
    (defaults aren't validated), an explicit null fails type validation (422).
    Unknown keys are rejected (422). Read the body with `sent()`, never `model_dump()`.
    """
    model_config = ConfigDict(
        alias_generator = to_camel,
        populate_by_name = True,
        extra = "forbid",
        str_strip_whitespace = True,
    )

    def sent(self) -> dict[str, Any]:
        """The fields present in the body, null included."""
        return self.model_dump(exclude_unset = True)
