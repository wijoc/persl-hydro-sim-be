from dataclasses import dataclass
from functools import cached_property
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import TypeAdapter, ValidationError

import logging

from app.shared.schemas.hydrology_data import FAO_ET_DEFAULTS, Fraction, EtConstant, NonNegativeEtConstant, PsychrometricConstant


logger = logging.getLogger(__name__)

class SettingGroup(str, Enum):
    EVAPOTRANSPIRATION = "evapotranspiration"


@dataclass(frozen = True)
class SettingDefinition:
    group: SettingGroup
    value_type: Any # pydantic type (Annotated allowed), same rule as the basin / project field
    default_value: Any # hardcoded fallback when setting value is empty
    description: str

    @cached_property
    def adapter(self) -> TypeAdapter:
        # Build the validator once per key, building it is ~200us vs ~3us to validate
        return TypeAdapter(self.value_type)

    def validate_value(self, value: Any) -> Any:
        # Validate input against the key type, empty -> None (use hardcoded default)
        if value is None or value == "":
            return None
        return self.adapter.validate_python(value)

    def to_storage(self, value: Any) -> Any:
        # Validate then convert to a JSON compatible value for settings.value (JSONB)
        # Decimal is stored as JSON string to keep exact digits, JSON number would be read back as float
        value = self.validate_value(value)
        if value is None:
            return None # SQL NULL, not JSON null

        if isinstance(value, Decimal):
            return format(value, "f") # plain notation, no 1E-7
        return self.adapter.dump_python(value, mode = "json")

    def from_storage(self, stored: Any) -> Any:
        # Convert JSON value from settings.value back to the key type, invalid stored value -> None (use hardcoded default)
        if stored is None or stored == "":
            return None
        try:
            return self.adapter.validate_python(stored)
        except ValidationError:
            logger.warning(f"Invalid stored setting value '{stored}' for type {self.value_type}, fallback to default")
            return None


# Registry of allowed setting keys, a key not listed here can not be created
# ET keys use the same names as basin_parameters columns
SETTING_DEFINITIONS: dict[str, SettingDefinition] = {
    "soil_heat_flux_density": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, EtConstant, FAO_ET_DEFAULTS["soil_heat_flux_density"],
        "Soil heat flux density G (MJ/m2/day). FAO-56 : 0 for daily step.",
    ),
    "shortcut_constant": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, PsychrometricConstant, FAO_ET_DEFAULTS["shortcut_constant"],
        "Psychrometric shortcut constant, gamma = constant x P (kPa/C). FAO-56 : 0.000665.",
    ),
    "correction_factor": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, NonNegativeEtConstant, FAO_ET_DEFAULTS["correction_factor"],
        "Penman modifikasi adjustment factor c. FAO-24 neutral value : 1.",
    ),
    "aerodynamic_roughness_multiplier": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, NonNegativeEtConstant, FAO_ET_DEFAULTS["aerodynamic_roughness_multiplier"],
        "Wind function multiplier, f(u) = 0.27 x (1 + 0.01 x u). FAO-24 : 0.27.",
    ),
    "static_buoyancy_constant": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, NonNegativeEtConstant, FAO_ET_DEFAULTS["static_buoyancy_constant"],
        "Wind function constant term, f(u) = 0.27 x (1 + 0.01 x u). FAO-24 : 1.",
    ),
    "wind_sensitivity_scaling_factor": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, NonNegativeEtConstant, FAO_ET_DEFAULTS["wind_sensitivity_scaling_factor"],
        "Wind function wind term, f(u) = 0.27 x (1 + 0.01 x u), u in km/day. FAO-24 : 0.01.",
    ),
    "angstrom_regression_constant": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, Fraction, FAO_ET_DEFAULTS["angstrom_regression_constant"],
        "Angstrom regression constant as, Rs = (as + bs x n/N) x Ra. FAO-56 : 0.25.",
    ),
    "albedo": SettingDefinition(
        SettingGroup.EVAPOTRANSPIRATION, Fraction, FAO_ET_DEFAULTS["albedo"],
        "Surface albedo for net shortwave radiation. FAO-56 grass reference : 0.23.",
    ),
}
