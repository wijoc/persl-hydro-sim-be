import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class InfiltrationCoefficientResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    soil_type_uid: uuid.UUID
    soil_type_name: str
    land_usage_uid: uuid.UUID
    land_usage_name: str
    infiltration_coefficient: Decimal
