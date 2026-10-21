import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.shared.schemas.hydrology_data import Fraction


class InfiltrationCoefficientItem(BaseModel):
    """ 1 cell of the soil type x land usage matrix, the (soil_type_uid, land_usage_uid) pair is the row identity. """
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    soil_type_uid: uuid.UUID
    land_usage_uid: uuid.UUID
    infiltration_coefficient: Fraction


class InfiltrationCoefficientSyncRequest(BaseModel):
    """ Full matrix replacement, all or nothing.
        Pair in input and in database -> updated, only in input -> created, only in database -> permanently deleted.
    """
    model_config = ConfigDict(
        from_attributes = True,
        alias_generator = to_camel,
        populate_by_name = True, # "True" to allow both alias and regular field name
    )

    coefficients: Annotated[list[InfiltrationCoefficientItem], Field(min_length = 1, max_length = 10000)]
