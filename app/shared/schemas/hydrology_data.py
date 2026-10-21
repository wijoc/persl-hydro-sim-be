from decimal import Decimal
from typing import Annotated

from pydantic import Field


# FAO standard fallbacks, used when the basin has no value for a constant
# FAO-56 (Allen et al. 1998) : soil heat flux, psychrometric shortcut constant, angstrom as, albedo
# FAO-24 (Doorenbos & Pruitt 1977) : penman modifikasi correction factor and wind function f(u) = 0.27 * (1 + 0.01 * u)
FAO_ET_DEFAULTS = {
    'soil_heat_flux_density': Decimal('0'),
    'shortcut_constant': Decimal('0.000665'),
    'correction_factor': Decimal('1.00'),
    'aerodynamic_roughness_multiplier': Decimal('0.27'),
    'static_buoyancy_constant': Decimal('1'),
    'wind_sensitivity_scaling_factor': Decimal('0.01'),
    'angstrom_regression_constant': Decimal('0.25'),
    'albedo': Decimal('0.23'),
}

# ET constant keys, same names as basin_parameters / project_basin_parameters columns
ET_PARAMETER_KEYS = tuple(FAO_ET_DEFAULTS)

# Fraction 0..1 with step 0.0001
Fraction = Annotated[Decimal, Field(ge = 0, le = 1, max_digits = 5, decimal_places = 4)]

# ET constant with step 0.0001, max 9.9999
EtConstant = Annotated[Decimal, Field(max_digits = 5, decimal_places = 4)]
NonNegativeEtConstant = Annotated[EtConstant, Field(ge = 0)]

# Psychrometric shortcut constant with step 0.000001, FAO-56 value is 0.000665
PsychrometricConstant = Annotated[Decimal, Field(ge = 0, max_digits = 8, decimal_places = 6)]
