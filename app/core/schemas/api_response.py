from typing import Generic, TypeVar, Any
from app.shared.schemas import PaginationResponse

from pydantic import BaseModel, ConfigDict, model_serializer
from pydantic.alias_generators import to_camel


T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel
    )

    status: int = 200
    success: bool
    message: str | None = None
    data: T
    meta: PaginationResponse | None = None

    @model_serializer(mode = 'wrap')
    def serialize_model(self, handler):
        res = handler(self)
        if res.get('meta') is None:
            res.pop('meta', None)
        return res


class ApiError(BaseModel): 
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel
    )
    
    status: int
    success: bool = False
    message: str
    errors: dict[str, list[str] | int] | None = None
    # Machine-readable reason, e.g. 4013 = access token expired (app.core.security.TokenError)
    code: int | None = None

class ApiNotFound(BaseModel): 
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel
    )
    
    status: int = 404
    message: str
    errors: None = None
    