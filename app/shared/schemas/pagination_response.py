from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class PaginationResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True # "True" to allow both alias and regular field name
    )
    
    page: int
    page_size: int
    total_pages: int
    total_results: int