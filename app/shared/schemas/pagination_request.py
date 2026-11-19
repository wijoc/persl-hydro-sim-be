from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


def _reject_zero(value: int) -> int:
    if value == 0:
        raise ValueError("Input should be -1 or between 1 and 100")
    return value


# 1.., or -1 for every row. A plain int (not `int | Literal[-1]`) so the
# "-1" string of a query parameter is coerced; Literal never coerces strings.
Limit = Annotated[int, Field(ge=-1), AfterValidator(_reject_zero)]


class PaginationRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True, # "True" to allow both alias and regular field name
    )

    page: int = Field(default=1, ge=1)
    limit: Limit = 10
    order: str = "asc"
    order_by: str = "created_at"
    search: str | None = None

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit if self.limit > 0 else 0
