from typing import Generic, TypeVar, Any
from app.shared.schemas import PaginationResponse

from pydantic import BaseModel, ConfigDict, model_serializer
from pydantic.alias_generators import to_camel


class ErrorData(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name 
    )
    
    field: str
    message: list[str]

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel
    )

    status: int = 200
    success: bool
    message: str | None = None
    data: T
    meta: PaginationResponse | None = None

    @model_serializer(mode='wrap')
    def serialize_model(self, handler) -> dict[str, Any]:
        res = handler(self)
        if res.get('meta') is None:
            res.pop('meta', None)
        return res


class ApiError(BaseModel): 
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel
    )
    
    status: int
    message: str
    errors: list[ErrorData] | None = None