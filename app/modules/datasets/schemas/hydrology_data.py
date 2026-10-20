from decimal import Decimal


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
