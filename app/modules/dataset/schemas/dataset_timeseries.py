from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator
from pydantic.alias_generators import to_camel


class EvaporationDataInput(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    mode: Literal["avg", "min_max"]
    avg: Decimal | None = None
    min: Decimal | None = None
    max: Decimal | None = None

    @model_validator(mode="after")
    def validate_mode_requirements(self) -> "EvaporationDataInput":
        if self.mode == "avg":
            if self.avg is None:
                raise ValueError("avg is required when mode is 'avg'")
        elif self.mode == "min_max":
            if self.min is None or self.max is None:
                raise ValueError("min and max are required when mode is 'min_max'")
        return self


class PenmanDataInput(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )
    
    temperature: EvaporationDataInput
    humidity: EvaporationDataInput
    wind_speed: EvaporationDataInput
    pressure: EvaporationDataInput
    solar_radiation: EvaporationDataInput

class DatasetTimeseriesInputRowRequest(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    date: str
    period_index: int | None = None
    rainy_days: int | None = None
    rainfall: float | None = None
    observed_discharge: float | None = None
    evapotranspiration: EvaporationDataInput | None = None
    penman: PenmanDataInput | None = None
    