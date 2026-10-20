from app.core.schemas import api_response
from typing import List
from app.models.dataset_time_series import DatasetTimeSeries as Timeseries
from decimal import Decimal
import uuid
import math
import calendar
import logging
import asyncio

from app.modules.datasets.schemas.dataset_data import ETSource, DatasetStatus, InputResolution

from app.modules.basins.basin_repository import BasinRepository
from app.modules.datasets.dataset_repository import DatasetRepository
from app.shared.helpers.hydrology_helper import HydrologyHelper

logger = logging.getLogger(__name__)

class EvapotranspirationService :
    def __init__(self, dataset_repository: DatasetRepository, basin_repository: BasinRepository):
        self.dataset_repository = dataset_repository
        self.basin_repository = basin_repository

    """ Run timeseries normalization and potential evapotranspiration (PET) calculation.
        Args:
            ctx: Optional TaskContext injected by TaskManager. Provides cooperative
                lifecycle control (pause/resume via asyncio.Event and cancellation
                checkpoints via asyncio.CancelledError inside the timeseries processing loop).
    """
    async def run_normalization(self, dataset_uid: uuid.UUID, mode: str, old_status: str, ctx = None):
        from app.modules.datasets.schemas.dataset_data import NormalizationMode
        from datetime import datetime
        
        logger.info(f"[{dataset_uid}] Starting {mode} normalization process...")
        
        # get dataset
        dataset = await self.dataset_repository.get_dataset_with_basin_by_uid(dataset_uid)
        if not dataset:
            logger.error(f"[{dataset_uid}] Dataset not found")
            raise Exception("Dataset not found")
        elif dataset and dataset.status not in (DatasetStatus.ON_QUEUE_NORMALIZATION, DatasetStatus.ON_QUEUE_NORMALIZATION.value, DatasetStatus.NORMALIZING, DatasetStatus.NORMALIZING.value):
            logger.error(f"[{dataset_uid}] Dataset is in invalid state: {dataset.status}")
            raise Exception("Dataset is not yet available for normalization, please validate dataset first!")
        
        # update dataset status
        await self.dataset_repository.update_status(dataset_uid, DatasetStatus.NORMALIZING)

        try:
            # Get inputted timeseries_by_dataset_uid
            timeseries = await self.dataset_repository.get_timeseries_by_dataset_uid(dataset_uid)
            if not timeseries:
                logger.error(f"[{dataset_uid}] No timeseries records found to normalize.")
                raise ValueError(f"No timeseries records found for dataset {dataset_uid}")
            logger.info(f"[{dataset_uid}] Found {len(timeseries)} timeseries records to normalize.")

            # Prepare Variable to hold normalized data
            normalized_data = {}
            penman_data = {}
            
            # Loop timeseries 
            for timeserie in timeseries:
                # Checkpoint: yield to event loop, wait if paused, or raise CancelledError if stopped
                if ctx:
                    await ctx.checkpoint()
                # Check what data set et_source
                if dataset.et_source_type == ETSource.PENMAN or dataset.et_source_type == ETSource.PENMAN_MOD:
                    # Calculate Geographical Data
                    row_geo_data = await self.calc_geographical_per_processor(dataset, timeserie)

                    # Calculate ET Potential
                    if dataset.et_source_type == ETSource.PENMAN:
                        row_pet_data = await self.calc_pet_penman_monteith(dataset, timeserie, row_geo_data)
                    elif dataset.et_source_type == ETSource.PENMAN_MOD:
                        row_pet_data = await self.calc_pet_penman_modifikasi(dataset, timeserie, row_geo_data)

                    # Cache geo data to insert
                    penman_data[timeserie.date] = row_geo_data
                    penman_data[timeserie.date]['et_potensial'] = row_pet_data
                    penman_data[timeserie.date]['period_index'] = timeserie.period_index
                else :
                    # manual ET 
                    if timeserie.date not in penman_data:
                        penman_data[timeserie.date] = {}
                    penman_data[timeserie.date]['et_potensial'] = timeserie.evapotranspiration_in_mm or 0
                    penman_data[timeserie.date]['period_index'] = timeserie.period_index


            # Aggregate Data based on dataset resolution
            normalized_data = await self.aggregate_data(timeseries, penman_data, dataset.input_resolution)

            # insert penman data
            await self.dataset_repository.insert_penman_data(dataset_uid, penman_data)

            # insert normalized-aggregated data
            await self.dataset_repository.insert_normalized_aggregated_data(dataset_uid, normalized_data)

            # update dataset status
            await self.dataset_repository.update_dataset_status_and_mode(dataset_uid, DatasetStatus.NORMALIZED)
            # Log success history
            await self.dataset_repository.insert_normalization_history(
                dataset_uid = dataset_uid,
                mode = mode,
                old_status = old_status,
                process_status = "success",
                comment = None
            )
            logger.info(f"[{dataset_uid}] Successfully completed normalization.")
        except asyncio.CancelledError:
            logger.info(f"[{dataset_uid}] Normalization was stopped/cancelled by user.")
            if mode == NormalizationMode.AUTOMATIC.value:
                await self.dataset_repository.update_status(dataset_uid, DatasetStatus.ERROR_NORMALIZATION)
            else:
                await self.dataset_repository.update_dataset_status_and_mode(dataset_uid, DatasetStatus.ERROR_NORMALIZATION, NormalizationMode.MANUAL.value)
            await self.dataset_repository.insert_normalization_history(
                dataset_uid = dataset_uid,
                mode = mode,
                old_status = old_status,
                process_status = "cancelled",
                comment = "Normalization stopped by user"
            )
            raise
        except Exception as e:
            error_message = str(e)
            logger.error(f"[{dataset_uid}] Error during normalization: {error_message}")
            await self.dataset_repository.db.rollback()
            
            if mode == NormalizationMode.AUTOMATIC.value:
                # automatic failure
                await self.dataset_repository.update_status(dataset_uid, DatasetStatus.ERROR_NORMALIZATION)
            else:
                # on-demand failure
                await self.dataset_repository.update_dataset_status_and_mode(dataset_uid, DatasetStatus.ERROR_NORMALIZATION, NormalizationMode.MANUAL.value)
                
            # Log error history
            await self.dataset_repository.insert_normalization_history(
                dataset_uid = dataset_uid,
                mode = mode,
                old_status = old_status,
                process_status = DatasetStatus.ERROR_NORMALIZATION.value,
                comment = error_message
            )
            raise e
        
    # Calculate Geo pre-processor
    # 
    # Step-by-step Calculation :
    # Saturation Vapor Pressure (es)
    # Actual Vapor Pressure (ea)
    # Solar Declination Angle (delta)
    # Sunset Hour Angle (ws)
    # Extraterrestrial Radiation (Ra)
    # Convert Solar Radiation (Rs) Sun Shine Hours (n)
    # Net Solar Radiation
        # Net ShortWave Radiation (Rns)
        # Clear-sky Radiation (Rso)
        # Net Longwave Radiation (Rnl)
        # Final Net Radiation (Rn)
    # Wind Speed Logarithmic Scaling (u)
    async def calc_geographical_per_processor(self, dataset, timeserie) -> dict:
        # Calc Saturation Vapor Pressure (es)
        saturation_vapor_pressure = self.calc_saturation_vapor_pressure(timeserie)
        
        # Calc Actual Vapor Pressure (ea)
        actual_vapor_pressure = self.calc_actual_vapor_pressure(saturation_vapor_pressure, timeserie)

        # Calc Solar Declination Angle (delta)
        solar_declanation_angle = self.calc_solar_declanation_angle(timeserie)

        # Sunset Hour Angle (ws)
        sunset_hour_angle = self.calc_sunset_hour_angle(dataset, solar_declanation_angle)

        # Extraterrestrial Radiation (Ra)
        extraterrestrial_radiation = self.calc_extraterrestrial_radiation(dataset, timeserie, solar_declanation_angle, sunset_hour_angle)

        # Convert Solar Radiation (Rs), Sun Shine Hours (n), and Sunlight Fraction
        solar_radiation, sun_shine_hours, sunlight_fraction = self.calc_sun_ray_data(timeserie, extraterrestrial_radiation, sunset_hour_angle, dataset)

        # Calculate Net Radiation
        pre_processor_data = {
            "actual_vapor_pressure" : actual_vapor_pressure,
            "solar_declanation_angle" : solar_declanation_angle,
            "extraterrestrial_radiation" : extraterrestrial_radiation,
        }
        net_radiation = self.calc_net_radiation(timeserie, pre_processor_data, solar_radiation, dataset)

        # windspeed logarithmic scalling
        windspeed_logarithmic_scalling = self.calc_wind_speed_logarithmic_scalling(timeserie)

        return {
            "actual_vapor_pressure" : actual_vapor_pressure,
            "saturation_vapor_pressure" : saturation_vapor_pressure,
            "solar_declanation_angle" : solar_declanation_angle,
            "sunset_hour_angle" : sunset_hour_angle,
            "extraterrestrial_radiation" : extraterrestrial_radiation,
            "solar_radiation" : solar_radiation,
            "sun_shine_hours" : sun_shine_hours,
            "sunlight_fraction" : sunlight_fraction,
            "net_radiation" : net_radiation,
            "windspeed_logarithmic_scalling" : windspeed_logarithmic_scalling
        }


    async def calc_pet_penman_monteith(self, dataset, timeserie, pre_processor_data: dict):
        # Formula
        # ET0 = (0.408 * delta * (Rn - G) + gamma * (900 / (T + 273))) * (1 / (delta + gamma * (u2 + 0.33))) where u2 is wind speed in m/s
        # where :
        # ET0 = reference evapotranspiration (mm/day)
        # Rn = net radiation at the crop surface (MJ/m2/day)
        # G = soil heat flux density (MJ/m2/day)
        # T = mean daily air temperature (°C)
        # u2 = wind speed at 2 m above the ground (m/s)
        # delta = slope of the vapor pressure curve at the mean air temperature (kPa/°C)
        # gamma = psychrometric constant (kPa/°C)

        # Get G (soil heat flux density), FAO-56 : G = 0 for daily step
        soil_heat_flux_density = HydrologyHelper.get_et_parameter(dataset, 'soil_heat_flux_density')

        # Get actual vapor pressure from pre-processor data (ea)
        actual_vapor_pressure = Decimal(str(pre_processor_data['actual_vapor_pressure']))

        # Get saturation vapor pressure from pre-processor data (es)
        saturation_vapor_pressure = Decimal(str(pre_processor_data['saturation_vapor_pressure']))
        
        # get net radiation from pre-processor data
        net_radiation = Decimal(str(pre_processor_data['net_radiation']))
        
        # get temperature from timeserie
        if timeserie.temperature_min and timeserie.temperature_max :
            temperature = (Decimal(str(timeserie.temperature_min)) + Decimal(str(timeserie.temperature_max))) / Decimal(2)
        else:
            temperature = Decimal(str(timeserie.temperature_avg or 0))
        
        # get delta from pre-processor data
        # Formula : 
        # delta = (4098 * es) / (T + 237.3)^2 
        # where : 
        # es = saturation vapor pressure (kPa)
        # T = mean daily air temperature (°C)
        delta = (Decimal('4098') * saturation_vapor_pressure) / ((temperature + Decimal('237.3')) ** 2)
        
        # get gamma from pre-processor data
        # Formula : 
        # gamma = (Cp * P) / (lambda * 0.622)
        # where :
        # Cp = specific heat of air at constant pressure (MJ/kg/°C)
        # P = atmospheric pressure (kPa)
        # lambda = latent heat of vaporization (MJ/kg)
        # or
        # gamma = Shortcut Constant x P
        # where :
        # Shortcut Constant = Cp / (lambda * epsilon) or fixed constant 0.000665 (kPa/°C)
        # Cp = specific heat of air at constant pressure (1.013 MJ/kg/°C)
        # P = atmospheric pressure (kPa) at sea level
        # lambda = latent heat of vaporization (2.45 MJ/kg)
        # epsilon = ratio of the molecular weight of water vapor to the molecular weight of dry air (0.622)
        shortcut_constant = HydrologyHelper.get_et_parameter(dataset, 'shortcut_constant')

        # Get Atmospheric Pressure
        if timeserie.pressure_min and timeserie.pressure_max :
            atmosphere_pressure = (Decimal(str(timeserie.pressure_min)) + Decimal(str(timeserie.pressure_max))) / Decimal(2)
        else:
            atmosphere_pressure = getattr(timeserie, 'pressure_avg', None)

        # If pressure is empty
        if not atmosphere_pressure:
            # Get elevation
            elevation = float(dataset.basin_elevation or 0)

            # Pressure = 101.3 * ((293 - 0.0065 * elevation) / 293) ^ 5.26
            pressure_calc = 101.3 * ((293.0 - 0.0065 * elevation) / 293.0) ** 5.26
            atmosphere_pressure = Decimal(str(round(pressure_calc, 6)))
        else:
            atmosphere_pressure = Decimal(str(atmosphere_pressure))

        gamma = shortcut_constant * atmosphere_pressure
        
        # get u2 from pre-processor data (u2)
        windspeed_logarithmic_scalling = Decimal(str(pre_processor_data['windspeed_logarithmic_scalling']))
        
        # Calculate evapotranspiration potential (ETo) using standard FAO-56 / SNI 7745:2012
        vapor_pressure_deficit = max(Decimal(0), saturation_vapor_pressure - actual_vapor_pressure)
        numerator = (Decimal('0.408') * delta * (net_radiation - soil_heat_flux_density) + gamma * (Decimal(900) / (temperature + Decimal(273))) * windspeed_logarithmic_scalling * vapor_pressure_deficit)
        denominator = (delta + gamma * (Decimal(1) + Decimal('0.34') * windspeed_logarithmic_scalling))
        evapotranspiration_potential = numerator / denominator
        
        return evapotranspiration_potential

        
    async def calc_pet_penman_modifikasi(self, dataset, timeserie, pre_processor_data: dict):
        # Formula :
        # ET0 = c * (W * Rn + (1 - W) * f(u) * (ea - ed))
        # where :
        # c = adjustment factor (depends on the method, typically 1.0 for Penman-Monteith)
        # W = weighting factor for net radiation (depends on the method)
        # Rn = net radiation (MJ/m2/day) but converted to mm/day
        # f(u) = wind function (depends on the method)
        # ea = saturation vapor pressure in milibar
        # ed = actual vapor pressure in milibar
        
        # Get c (adjustment factor)
        correction_factor = HydrologyHelper.get_et_parameter(dataset, 'correction_factor')

        # get delta and gamma from helper function
        delta = Decimal(str(self.calc_delta(dataset, timeserie, pre_processor_data)))
        gamma = Decimal(str(self.calc_gamma(dataset, timeserie)))
        
        # calculate delta and gamma in mbar 
        delta_mbar = Decimal(10) * delta
        gamma_mbar = Decimal(10) * gamma

        # Calculate W 
        # Formula : W = 0.408 * delta / (delta + gamma)
        W = Decimal('0.408') * delta_mbar / (delta_mbar + gamma_mbar)
        
        # get u2 from pre-processor data (u2)
        windspeed_logarithmic_scalling = Decimal(str(pre_processor_data['windspeed_logarithmic_scalling']))

        # get actual vapor pressure in milibar (ed)
        actual_vapor_pressure = Decimal(str(pre_processor_data['actual_vapor_pressure']))
        actual_vapor_pressure_milibar = actual_vapor_pressure * Decimal(10)

        # get saturation vapor pressure in milibar (ea)
        saturation_vapor_pressure = Decimal(str(pre_processor_data['saturation_vapor_pressure']))
        saturation_vapor_pressure_milibar = saturation_vapor_pressure * Decimal(10)
        
        # get net radiation and convert to mm/day (Rn)
        net_radiation = Decimal(str(pre_processor_data['net_radiation']))
        net_radiation = net_radiation / Decimal('2.45')

        # calculate function windspeed
        # Formula :
        # f(u) = (u2 + 0.33) / 24.6
        # or : f(u) = The Aerodynamic Roughness Multiplier * (The Static Buoyancy Constant + The Wind Sensitivity Scaling Factor * u2)
        # where :
        # The Aerodynamic Roughness Multiplier = 0.27
        # The Static Buoyancy Constant = 1
        # The Wind Sensitivity Scaling Factor = 0.01
        # u2 = wind speed at 2 m above the ground (m/s)
        aerodynamic_roughness_multiplier = HydrologyHelper.get_et_parameter(dataset, 'aerodynamic_roughness_multiplier')
        static_buoyancy_constant = HydrologyHelper.get_et_parameter(dataset, 'static_buoyancy_constant')
        wind_sensitivity_scaling_factor = HydrologyHelper.get_et_parameter(dataset, 'wind_sensitivity_scaling_factor')

        function_windspeed = aerodynamic_roughness_multiplier * (static_buoyancy_constant + wind_sensitivity_scaling_factor * windspeed_logarithmic_scalling)

        # Calculate Penman-Modifikasi Evapotranspiration
        evapotranspiration = correction_factor * (W * net_radiation + (Decimal(1) - W) * function_windspeed * (saturation_vapor_pressure_milibar - actual_vapor_pressure_milibar))
        
        return evapotranspiration


    def calc_delta(self, dataset, timeserie, pre_processor_data) -> Decimal:
        # Get saturation vapor pressure from pre-processor data (es)
        saturation_vapor_pressure = Decimal(str(pre_processor_data['saturation_vapor_pressure']))
        
        # get temperature from timeserie
        if timeserie.temperature_min and timeserie.temperature_max :
            temperature = (Decimal(str(timeserie.temperature_min)) + Decimal(str(timeserie.temperature_max))) / Decimal(2)
        else:
            temperature = Decimal(str(timeserie.temperature_avg or 0))
        
        # get delta from pre-processor data
        # Formula : 
        # delta = (4098 * es) / (T + 237.3)^2 
        # where : 
        # es = saturation vapor pressure (kPa)
        # T = mean daily air temperature (°C)
        delta = (Decimal('4098') * saturation_vapor_pressure) / ((temperature + Decimal('237.3')) ** 2)

        return delta


    def calc_gamma(self, dataset, timeserie) -> Decimal:
        # get gamma from pre-processor data
        # Formula : 
        # gamma = (Cp * P) / (lambda * 0.622)
        # where :
        # Cp = specific heat of air at constant pressure (MJ/kg/°C)
        # P = atmospheric pressure (kPa)
        # lambda = latent heat of vaporization (MJ/kg)
        # or
        # gamma = Shortcut Constant x P
        # where :
        # Shortcut Constant = Cp / (lambda * epsilon) or fixed constant 0.000665 (kPa/°C)
        # Cp = specific heat of air at constant pressure (1.013 MJ/kg/°C)
        # P = atmospheric pressure (kPa) at sea level
        # lambda = latent heat of vaporization (2.45 MJ/kg)
        # epsilon = ratio of the molecular weight of water vapor to the molecular weight of dry air (0.622)
        shortcut_constant = HydrologyHelper.get_et_parameter(dataset, 'shortcut_constant')

        # Get Atmospheric Pressure
        if timeserie.pressure_min and timeserie.pressure_max :
            atmosphere_pressure = (Decimal(str(timeserie.pressure_min)) + Decimal(str(timeserie.pressure_max))) / Decimal(2)
        else:
            atmosphere_pressure = getattr(timeserie, 'pressure_avg', None)

        # If pressure is empty
        if not atmosphere_pressure:
            # Get elevation
            elevation = float(dataset.basin_elevation or 0)

            # Pressure = 101.3 * ((293 - 0.0065 * elevation) / 293) ^ 5.26
            pressure_calc = 101.3 * ((293.0 - 0.0065 * elevation) / 293.0) ** 5.26
            atmosphere_pressure = Decimal(str(round(pressure_calc, 6)))
        else:
            atmosphere_pressure = Decimal(str(atmosphere_pressure))

        gamma = shortcut_constant * atmosphere_pressure

        return gamma


    def calc_saturation_vapor_pressure(self, timeserie) -> Decimal:
        # Formula : 
        # es = tenten equation * exp (latent heat coefficient * T / (T + Temperature shift factor)) 
        # where :
        # es = saturation vapor pressure (kPa)
        # T = air temperature (°C)
        # latent heat coefficient = 17.27
        # Temperature shift factor = 237.3
        # tenten equation = 0.6108
        
        # Get Air Temperature
        if timeserie.temperature_min and timeserie.temperature_max :
            t_min = float(timeserie.temperature_min)
            t_max = float(timeserie.temperature_max)
            svp_min = 0.6108 * math.exp((17.27 * t_min) / (t_min + 237.3))
            svp_max = 0.6108 * math.exp((17.27 * t_max) / (t_max + 237.3))
            saturation_vapor_pressure = Decimal(str(round((svp_min + svp_max) / 2.0, 6)))
        else:
            temp = float(timeserie.temperature_avg or 0)
            svp = 0.6108 * math.exp((17.27 * temp) / (temp + 237.3))
            saturation_vapor_pressure = Decimal(str(round(svp, 6)))
            
        return saturation_vapor_pressure


    def calc_actual_vapor_pressure(self, saturation_vapor_pressure: Decimal, timeserie) -> Decimal:
        # Formula : 
        # ea = es * (RH / 100)
        # where :
        # es = saturation vapor pressure
        # RH = relative humidity (%)
        
        # Get Relative Humidity
        h_min = getattr(timeserie, 'humidity_percentage_min', None) or getattr(timeserie, 'humidity_min', None)
        h_max = getattr(timeserie, 'humidity_percentage_max', None) or getattr(timeserie, 'humidity_max', None)
        h_avg = getattr(timeserie, 'humidity_percentage_avg', None) or getattr(timeserie, 'humidity_avg', None)

        if h_min is not None and h_max is not None:
            actual_vapor_pressure_min = saturation_vapor_pressure * (Decimal(str(h_min)) / Decimal(100))
            actual_vapor_pressure_max = saturation_vapor_pressure * (Decimal(str(h_max)) / Decimal(100))
            actual_vapor_pressure = (actual_vapor_pressure_min + actual_vapor_pressure_max) / Decimal(2)
        elif h_avg is not None:
            actual_vapor_pressure = saturation_vapor_pressure * (Decimal(str(h_avg)) / Decimal(100))
        else:
            actual_vapor_pressure = Decimal(0)
            
        return actual_vapor_pressure
        

    def calc_solar_declanation_angle(self, timeserie) -> Decimal:
        # Formula : 
        # delta = 0.409 * sin (2*PI * (J - 284) / 365)
        # where :
        # J = day of the year (1 - 365)
        # 

        day_of_year = timeserie.date.timetuple().tm_yday
        solar_declanation_angle = 0.409 * math.sin((2.0 * math.pi * (day_of_year - 284)) / 365.0)
        return Decimal(str(round(solar_declanation_angle, 6)))


    def calc_sunset_hour_angle(self, dataset, solar_declanation_angle) -> Decimal:
        # Formula : 
        # ws = arccos (-tan(phi) * tan(delta))
        # where :
        # phi = latitude (radian)
        # delta = solar declanation angle (radian)
        
        # Get basin latitude
        latitude = float(dataset.basin_center_latitude or 0)
        
        # Convert latitude to radian
        radian_latitude = math.radians(latitude)

        # Calculate sunset hour angle
        delta_val = float(solar_declanation_angle)
        arg = -math.tan(radian_latitude) * math.tan(delta_val)
        arg = max(-1.0, min(1.0, arg))
        sunset_hour_angle = math.acos(arg)

        return Decimal(str(round(sunset_hour_angle, 6)))


    def calc_extraterrestrial_radiation(self, dataset, timeserie, solar_declanation_angle: Decimal, sunset_hour_angle: Decimal) -> Decimal:
        # Formula : 
        # Ra = (24 * 60 / PI) * (Gsc * (dr * (ws * sin(phi) * sin(delta)) + cos(phi) * cos(delta) * sin(ws)))
        # where :
        # Gsc = solar constant (MJ/m2/min)
        # dr = inverse relative distance Earth-Sun
        # ws = sunset hour angle (radian)
        # phi = latitude (radian)
        # delta = solar declanation angle (radian)
        
        # Get solar constant
        solar_constant = 0.0820
        
        # Get inverse relative distance Earth-Sun
        day_of_year = timeserie.date.timetuple().tm_yday
        dr = 1.0 + 0.033 * math.cos((2.0 * math.pi * day_of_year) / 365.0)

        # Get basin latitude
        latitude = float(dataset.basin_center_latitude or 0)
        
        # Convert latitude to radian
        radian_latitude = math.radians(latitude)
        ws = float(sunset_hour_angle)
        delta = float(solar_declanation_angle)
        
        # Calculate extraterrestrial radiation
        term = (ws * math.sin(radian_latitude) * math.sin(delta)) + (math.cos(radian_latitude) * math.cos(delta) * math.sin(ws))
        ra = (24.0 * 60.0 / math.pi) * solar_constant * dr * term
        
        return Decimal(str(round(ra, 6)))
        

    def calc_wind_speed_logarithmic_scalling(self, timeserie) -> Decimal:
        # Formula
        # u2 = (u1 * 4.87) / (67.8 * z2 - 5.42)
        
        # Get wind speed
        if timeserie.wind_speed_min and timeserie.wind_speed_max:
            wind_speed = (Decimal(str(timeserie.wind_speed_min)) + Decimal(str(timeserie.wind_speed_max))) / Decimal(2)
        else:
            wind_speed = Decimal(str(getattr(timeserie, 'wind_speed_avg', getattr(timeserie, 'wind_speed', None)) or 0))

        # Get wind speed height
        wind_speed_height = Decimal(str(getattr(timeserie, 'wind_speed_height', None) or 2))
        if wind_speed_height <= Decimal('0.08'):
            wind_speed_height = Decimal(2)
        
        # Calculate wind speed logarithmic scalling with ln() as in FAO-56 Eq. 47
        denom_arg = float(Decimal('67.8') * wind_speed_height - Decimal('5.42'))
        denom_log = math.log(max(1.0, denom_arg))
        wind_speed_logarithmic_scalling = (wind_speed * Decimal('4.87')) / Decimal(str(round(denom_log, 6)))

        return wind_speed_logarithmic_scalling
        

    def calc_solar_radiation (self, fraction, extraterrestrial_radiation: Decimal, dataset = None) -> Decimal : 
        # Get angstrom regression constant
        regression_constant = {
            'a': HydrologyHelper.get_et_parameter(dataset, 'angstrom_regression_constant'),
            'b': Decimal('0.50')
        }

        # Formula : 
        # Rs = (a + b * n) * Ra
        # where :
        # Rs = solar radiation
        # n/N = sunshine hours / max daylength or sunlight fraction
        # Ra = extraterrestrial radiation
        # a, b = angstrom regression constant
        
        # Calculate solar radiation
        fraction_dec = Decimal(str(fraction))
        # Ensure fraction (n/N) is a ratio in range [0, 1]. If passed as percentage (e.g. 34.12%), scale by 100
        ratio = (fraction_dec / Decimal(100)) if fraction_dec > Decimal(1) else fraction_dec
        solar_radiation = (regression_constant['a'] + regression_constant['b'] * ratio) * Decimal(str(extraterrestrial_radiation))
        
        return solar_radiation
        
    
    def calc_sun_ray_data(self, timeserie, extraterrestrial_radiation: Decimal, sunset_hour_angle: Decimal, dataset = None) -> tuple[Decimal, Decimal, Decimal]:
        # Get sunshine hours from time series
        sunshine_hours_min = getattr(timeserie, 'sunshine_hours_min', None)
        sunshine_hours_max = getattr(timeserie, 'sunshine_hours_max', None)
        if sunshine_hours_min is not None and sunshine_hours_max is not None:
            sun_shine_hours = (Decimal(str(sunshine_hours_min)) + Decimal(str(sunshine_hours_max))) / Decimal(2)
        else:
            sh_val = getattr(timeserie, 'sunshine_hours', getattr(timeserie, 'sun_shine_hours_avg', None))
            sun_shine_hours = Decimal(str(sh_val)) if sh_val is not None else None

        # Get sunlight fraction from timeserie
        sunlight_fraction_min = getattr(timeserie, 'sunlight_fraction_min', None)
        sunlight_fraction_max = getattr(timeserie, 'sunlight_fraction_max', None)
        if sunlight_fraction_min is not None and sunlight_fraction_max is not None:
            sunlight_fraction = (Decimal(str(sunlight_fraction_min)) + Decimal(str(sunlight_fraction_max))) / Decimal(2)
        else:
            sf_val = getattr(timeserie, 'sunlight_fraction', getattr(timeserie, 'sunlight_fraction_avg', None))
            sunlight_fraction = Decimal(str(sf_val)) if sf_val is not None else None

        # Get solar radiation
        solar_radiation_min = getattr(timeserie, 'solar_radiation_min', None)
        solar_radiation_max = getattr(timeserie, 'solar_radiation_max', None)
        if solar_radiation_min is not None and solar_radiation_max is not None:
            solar_radiation = (Decimal(str(solar_radiation_min)) + Decimal(str(solar_radiation_max))) / Decimal(2)
        else:
            sr_val = getattr(timeserie, 'solar_radiation', getattr(timeserie, 'solar_radiation_avg', None))
            solar_radiation = Decimal(str(sr_val)) if sr_val is not None else None

        # calculate Maximum Day Length (N)
        maximum_day_length = (Decimal(24) / Decimal(str(math.pi))) * Decimal(str(sunset_hour_angle))

        # Do conversion if data solar_radiation is available and sunshine is not available
        if solar_radiation is not None and solar_radiation > Decimal(0):
            # convert sunshine hours
            sun_shine_hours = self.convert_sunshine_hours(solar_radiation, extraterrestrial_radiation, maximum_day_length, dataset)

            # convert sunlight fraction
            sunlight_fraction = self.convert_sunlight_fraction(solar_radiation, extraterrestrial_radiation, float(HydrologyHelper.get_et_parameter(dataset, 'angstrom_regression_constant')))
            # Store as percentage (0 - 100%) consistent with BMKG/database convention
            if sunlight_fraction <= Decimal(1):
                sunlight_fraction = sunlight_fraction * Decimal(100)
        else :            
            # get both sunshine hours and sunlight fraction
            fraction = Decimal(0)
            if sun_shine_hours is not None:
                if sunlight_fraction is None:
                    fraction = (sun_shine_hours / maximum_day_length) if maximum_day_length > Decimal(0) else Decimal(0)
                    sunlight_fraction = fraction * Decimal(100)
                else:
                    fraction = (sunlight_fraction / Decimal(100)) if sunlight_fraction > Decimal(1) else sunlight_fraction
            else:
                if sunlight_fraction is not None:
                    fraction = (sunlight_fraction / Decimal(100)) if sunlight_fraction > Decimal(1) else sunlight_fraction
                    sun_shine_hours = fraction * maximum_day_length
                else:
                    sun_shine_hours = Decimal(0)
                    sunlight_fraction = Decimal(0)

            # Calculate solar radiation
            solar_radiation = self.calc_solar_radiation(fraction, extraterrestrial_radiation, dataset)
        
        return Decimal(str(round(solar_radiation, 4))), Decimal(str(round(sun_shine_hours, 2))), Decimal(str(round(sunlight_fraction, 4)))


    def convert_sunshine_hours(self, solar_radiation: Decimal | float, extraterrestrial_radiation: Decimal | float, max_daylight_hours_N: Decimal | float, dataset = None) -> Decimal:
        # Get regression constant from basin parameters
        regression_constant = {
            'as': float(HydrologyHelper.get_et_parameter(dataset, 'angstrom_regression_constant')),
            'bs': 0.50
        }

        # Compute the fraction first
        fraction = float(self.convert_sunlight_fraction(solar_radiation, extraterrestrial_radiation, regression_constant['as'], regression_constant['bs']))
        if fraction > 1.0:
            fraction = fraction / 100.0
        
        # Scale by maximum daylight duration (N)
        sunshine_hours_n = fraction * float(max_daylight_hours_N)

        # Or using the algebraic inverse (reversal) of the Angstrom-Prescott equation
        # sunshine_hours = ((solar_radiation / extraterrestrial_radiation) - regression_constant['as']) / regression_constant['bs']
        
        return Decimal(str(round(sunshine_hours_n, 2)))


    def convert_sunlight_fraction(self, solar_radiation: Decimal | float, extraterrestrial_radiation: Decimal | float, as_const: float = 0.25, bs_const: float = 0.50) -> Decimal:
        ra_val = float(extraterrestrial_radiation)
        if ra_val <= 0:
            return Decimal('0.0')
        
        fraction = ((float(solar_radiation) / ra_val) - as_const) / bs_const
        
        # Boundary guard: fraction must physically stay between 0.0 (0%) and 1.0 (100%)
        bounded_fraction = max(0.0, min(1.0, fraction))
        return Decimal(str(round(bounded_fraction, 4)))

    
    def calc_net_radiation(self, timeserie, pre_processor_data: dict, solar_radiation: Decimal, dataset = None) -> Decimal:
        # Net ShortWave Radiation (Rns)
        net_shortwave_radiation = self.calc_net_shortwave_radiation(timeserie, solar_radiation, dataset)

        # Clear-sky Radiation (Rso)
        clear_sky_radiation = self.calc_clear_sky_radiation(pre_processor_data['extraterrestrial_radiation'], dataset)

        # Net Longwave Radiation (Rnl)
        pre_calc_radiation_data = {
            "clear_sky_radiation" : clear_sky_radiation,
            "actual_vapor_pressure" : pre_processor_data["actual_vapor_pressure"],
        }
        net_longwave_radiation = self.calc_net_longwave_radiation(timeserie, pre_calc_radiation_data, solar_radiation)
        
        # Final Net Radiation (Rn)
        final_net_radiation = net_shortwave_radiation - net_longwave_radiation
        
        return final_net_radiation


    def calc_net_shortwave_radiation(self, timeserie, solar_radiation: Decimal, dataset = None) -> Decimal:
        # Formula :
        # Rns = (1 - albedo) * Rs
        # where :
        # Rns = net shortwave radiation (MJ/m2/day)
        # Rs = solar radiation avg (MJ/m2/day)
        # albedo = surface albedo (dimensionless), default indonesia albedo 0.23

        # Get Albedo Value
        albedo = HydrologyHelper.get_et_parameter(dataset, 'albedo')

        # Calculate Net Shortwave Radiation
        net_shortwave_radiation = (Decimal(1) - albedo) * Decimal(str(solar_radiation))
        
        return net_shortwave_radiation     


    def calc_clear_sky_radiation(self, extraterrestrial_radiation: Decimal, dataset = None) -> Decimal:
        # Formula :
        # Rso = (as + bs) * Ra
        # where : 
        # Rso = clear sky radiation (MJ/m2/day)
        # Ra = extraterrestrial radiation (MJ/m2/day)
        # as, bs = regression constant

        # Get regression constant from basin parameters
        regression_constant = {
            'as': HydrologyHelper.get_et_parameter(dataset, 'angstrom_regression_constant'),
            'bs': Decimal('0.50')
        }

        # Calculate Clear Sky Radiation
        clear_sky_radiation = (regression_constant['as'] + regression_constant['bs']) * Decimal(str(extraterrestrial_radiation))
        
        return clear_sky_radiation


    def calc_net_longwave_radiation(self, timeserie, pre_calc_radiation_data: dict, solar_radiation: Decimal) -> Decimal:
        # Formula :
        # Rnl = sigma * (Tk_avg) * (0.34 - 0.14 * sqrt(ea)) * (1.35 * Rs/Rso - 0.35)
        # where :
        # Rnl = net longwave radiation (MJ/m2/day)
        # sigma = stefan-boltzman constant (MJ/m2/day/K4)
        # Tk_avg = mean air temperature (K / Kelvin)
        # ea = actual vapor pressure (kPa)
        # Rs = solar radiation (MJ/m2/day)
        # Rso = clear sky radiation (MJ/m2/day)

        # Get sigma / stefan-boltzman constant (MJ/m2/day/K4)
        sigma = Decimal('4.903e-9')

        # Get mean air temperature
        if timeserie.temperature_min and timeserie.temperature_max :
            # Convert temperature to Kelvin
            temperature_kelvin_min = Decimal(str(timeserie.temperature_min)) + Decimal('273.15')
            temperature_kelvin_max = Decimal(str(timeserie.temperature_max)) + Decimal('273.15')

            temperature_kelvin = ((temperature_kelvin_min ** 4) + (temperature_kelvin_max ** 4)) / Decimal(2)

        else:
            # Convert temperature to Kelvin
            if hasattr(timeserie, 'temperature_avg') and timeserie.temperature_avg is not None:
                temperature_kelvin_avg = Decimal(str(timeserie.temperature_avg)) + Decimal('273.15')
            elif hasattr(timeserie, 'temperature') and timeserie.temperature is not None:
                temperature_kelvin_avg = Decimal(str(timeserie.temperature)) + Decimal('273.15')
            else:
                raise Exception("No temperature data found")

            temperature_kelvin = temperature_kelvin_avg ** 4

        # Get Clear Sky Radiation
        clear_sky_radiation = Decimal(str(pre_calc_radiation_data['clear_sky_radiation']))

        # Get Actual Vapor Pressure
        actual_vapor_pressure = Decimal(str(pre_calc_radiation_data['actual_vapor_pressure']))
        sqrt_ea = Decimal(str(round(math.sqrt(float(actual_vapor_pressure)), 6)))

        # Calculate Net Longwave Radiation
        ratio = (Decimal(str(solar_radiation)) / clear_sky_radiation) if clear_sky_radiation > 0 else Decimal(0)
        net_longwave_radiation = sigma * temperature_kelvin * (Decimal('0.34') - Decimal('0.14') * sqrt_ea) * (Decimal('1.35') * ratio - Decimal('0.35'))
        
        return net_longwave_radiation


    async def aggregate_data(self, timeseries: List[Timeseries], penman_data: dict, input_resolution: str):
        # Split by input resolution
        if input_resolution == InputResolution.DAILY.value:
            biweekly_normalized_data, annual_normalized_data = await self.aggregate_data_by_resolution(timeseries, penman_data, InputResolution.BIWEEKLY.value)
            monthly_normalized_data, annual_normalized_data = await self.aggregate_data_by_resolution(timeseries, penman_data, InputResolution.MONTHLY.value)
            
            return {
                "annual": { "annual": { 1: annual_normalized_data } },
                InputResolution.BIWEEKLY: biweekly_normalized_data,
                InputResolution.MONTHLY: monthly_normalized_data,
            }
        elif input_resolution == InputResolution.BIWEEKLY.value:
            biweekly_normalized_data, annual_normalized_data = await self.aggregate_data_by_resolution(timeseries, penman_data, InputResolution.BIWEEKLY.value)
            monthly_normalized_data, annual_normalized_data = await self.aggregate_data_by_resolution(timeseries, penman_data, InputResolution.MONTHLY.value)
            
            return {
                "annual": { "annual": { 1: annual_normalized_data } },
                InputResolution.BIWEEKLY: biweekly_normalized_data,
                InputResolution.MONTHLY: monthly_normalized_data,
            }
        else:
            monthly_normalized_data, annual_normalized_data = await self.aggregate_data_by_resolution(timeseries, penman_data, InputResolution.MONTHLY.value)
            
            return {
                "annual": { "annual": { 1: annual_normalized_data } },
                InputResolution.MONTHLY: monthly_normalized_data,
            }


    async def aggregate_data_by_resolution(self, timeseries: List[Timeseries], penman_data: dict, output_resolution: str) -> dict:
        if not timeseries:
            return {}, {}

        aggregate_data = {}
        annual_aggregate_data = {
            'date': timeseries[0].date.replace(month=1, day=1) if timeseries else None,
            'period_index': 1,
            'rainfall': 0,
            'rainyday': 0,
            'total_days': 0,
            'evapotranspiration': 0,
            'solar_radiation': 0,
            'actual_vapor_pressure': 0,
            'temperature_min': 0,
            'temperature_max': 0,
            'temperature_avg': 0,
        }

        # Loop timeseries
        for timeserie in timeseries:
            # Set Date Key
            month = timeserie.date.month
            year = timeserie.date.year
            month_key = f"{year}-{month:02d}"

            if month_key not in aggregate_data:
                aggregate_data[month_key] = {}

            if output_resolution == InputResolution.BIWEEKLY.value:
                if timeserie.date.day <= 15:
                    period_index = 1
                    period_day_of_month = timeserie.date.replace(day=1)
                    total_days = 15
                else:
                    period_index = 2 
                    period_day_of_month = timeserie.date.replace(day = 16)
                    total_days = calendar.monthrange(year, month)[1] - 15
            else:
                period_index = 1
                period_day_of_month = timeserie.date.replace(day = 1)
                total_days = calendar.monthrange(year, month)[1]

            if period_index not in aggregate_data[month_key]:
                aggregate_data[month_key][period_index] = {
                    "date": period_day_of_month,
                    "period_index": period_index,
                    "rainfall": Decimal(0),
                    "rainyday": 0,
                    "evapotranspiration": Decimal(0),
                    "observed_discharge_sum": Decimal(0),
                    "observed_discharge_count": 0,
                    "sun_shine_hours_sum": Decimal(0),
                    "sun_shine_hours_count": 0,
                    "sunlight_fraction_sum": Decimal(0),
                    "sunlight_fraction_count": 0,
                    "solar_radiation_sum": Decimal(0),
                    "solar_radiation_count": 0,
                    "total_days": total_days,
                }
            
            # SUM Rainfall
            aggregate_data[month_key][period_index]["rainfall"] += Decimal(str(timeserie.rainfall_in_mm or 0))

            # Aggregate annual
            annual_aggregate_data["rainfall"] += Decimal(str(timeserie.rainfall_in_mm or 0))
            
            # SUM Rainyday
            if timeserie.rainfall_in_mm and timeserie.rainfall_in_mm > 0:
                aggregate_data[month_key][period_index]["rainyday"] += 1

                # aggregate annual
                annual_aggregate_data["rainyday"] += 1
                annual_aggregate_data["total_days"] += 1

            # SUM ET
            if timeserie.date in penman_data and "et_potensial" in penman_data[timeserie.date]:
                aggregate_data[month_key][period_index]["evapotranspiration"] += Decimal(str(penman_data[timeserie.date]["et_potensial"] or 0))

            # AVG Sun Shine Hours
            sun_shine_hours = getattr(timeserie, 'sun_shine_hours', getattr(timeserie, 'sun_shine_hours_avg', None))
            if sun_shine_hours is not None:
                aggregate_data[month_key][period_index]["sun_shine_hours_sum"] += Decimal(str(sun_shine_hours))
                aggregate_data[month_key][period_index]["sun_shine_hours_count"] += 1
            elif timeserie.date in penman_data and "sun_shine_hours" in penman_data[timeserie.date]:
                aggregate_data[month_key][period_index]["sun_shine_hours_sum"] += Decimal(str(penman_data[timeserie.date]["sun_shine_hours"] or 0))
                aggregate_data[month_key][period_index]["sun_shine_hours_count"] += 1

            # AVG Sunlight fraction
            sunlight_fraction = getattr(timeserie, 'sunlight_fraction', getattr(timeserie, 'sunlight_fraction_avg', None))
            if sunlight_fraction:
                aggregate_data[month_key][period_index]["sunlight_fraction_sum"] += Decimal(str(sunlight_fraction))
                aggregate_data[month_key][period_index]["sunlight_fraction_count"] += 1

            # AVG Solar Radiation
            solar_radiation = getattr(timeserie, 'solar_radiation', getattr(timeserie, 'solar_radiation_avg', None))
            if solar_radiation is not None:
                aggregate_data[month_key][period_index]["solar_radiation_sum"] += Decimal(str(solar_radiation))
                aggregate_data[month_key][period_index]["solar_radiation_count"] += 1
            elif timeserie.date in penman_data and "solar_radiation" in penman_data[timeserie.date]:
                aggregate_data[month_key][period_index]["solar_radiation_sum"] += Decimal(str(penman_data[timeserie.date]["solar_radiation"] or 0))
                aggregate_data[month_key][period_index]["solar_radiation_count"] += 1

            # AVG Obeserved Discharge
            if hasattr(timeserie, 'observed_discharge_q') and timeserie.observed_discharge_q is not None:
                aggregate_data[month_key][period_index]["observed_discharge_sum"] += Decimal(str(timeserie.observed_discharge_q))
                aggregate_data[month_key][period_index]["observed_discharge_count"] += 1
        
        # Loop aggregate to get observed_discharge_avg
        for m_key in aggregate_data:
            for p_idx in aggregate_data[m_key]:
                # get mean of sunshine hours
                sun_shine_count = aggregate_data[m_key][p_idx]["sun_shine_hours_count"]
                if sun_shine_count > 0:
                    aggregate_data[m_key][p_idx]["sun_shine_hours_avg"] = (
                        aggregate_data[m_key][p_idx]["sun_shine_hours_sum"] / Decimal(str(sun_shine_count))
                    )
                else:
                    aggregate_data[m_key][p_idx]["sun_shine_hours_avg"] = Decimal(0)

                # get mean of sunlight fraction
                sunlight_fraction_count = aggregate_data[m_key][p_idx]["sunlight_fraction_count"]
                if sunlight_fraction_count > 0:
                    aggregate_data[m_key][p_idx]["sunlight_fraction_avg"] = (
                        aggregate_data[m_key][p_idx]["sunlight_fraction_sum"] / Decimal(str(sunlight_fraction_count))
                    )
                else:
                    aggregate_data[m_key][p_idx]["sunlight_fraction_avg"] = Decimal(0)

                # get mean of solar radiation
                solar_radiation_count = aggregate_data[m_key][p_idx]["solar_radiation_count"]
                if solar_radiation_count > 0:
                    aggregate_data[m_key][p_idx]["solar_radiation_avg"] = (
                        aggregate_data[m_key][p_idx]["solar_radiation_sum"] / Decimal(str(solar_radiation_count))
                    )
                else:
                    aggregate_data[m_key][p_idx]["solar_radiation_avg"] = Decimal(0)

                # get mean of obeserved discharge
                observed_discharge_count = aggregate_data[m_key][p_idx]["observed_discharge_count"]
                if observed_discharge_count > 0:
                    aggregate_data[m_key][p_idx]["observed_discharge_avg"] = (
                        aggregate_data[m_key][p_idx]["observed_discharge_sum"] / Decimal(str(observed_discharge_count))
                    )
                else:
                    aggregate_data[m_key][p_idx]["observed_discharge_avg"] = None

        # Calculate average rainfall and total_days in annual_aggregate_data
        annual_aggregate_data["rainfall"] = Decimal(0)
        annual_aggregate_data["rainyday"] = 0
        annual_aggregate_data["total_days"] = 0
        annual_aggregate_data["evapotranspiration"] = Decimal(0)
        
        # aggregate each field average
        sum_fields = ["sun_shine_hours", "sunlight_fraction", "solar_radiation", "observed_discharge"]
        for f in sum_fields:
            annual_aggregate_data[f"{f}_sum"] = Decimal(0)
            annual_aggregate_data[f"{f}_count"] = 0
            
        for m_key in aggregate_data:
            for p_idx in aggregate_data[m_key]:
                data = aggregate_data[m_key][p_idx]
                annual_aggregate_data["rainfall"] += data["rainfall"]
                annual_aggregate_data["rainyday"] += data["rainyday"]
                annual_aggregate_data["total_days"] += data["total_days"]
                annual_aggregate_data["evapotranspiration"] += data["evapotranspiration"]
                
                for f in sum_fields:
                    annual_aggregate_data[f"{f}_sum"] += data[f"{f}_sum"]
                    annual_aggregate_data[f"{f}_count"] += data[f"{f}_count"]
                    
        for f in sum_fields:
            if annual_aggregate_data[f"{f}_count"] > 0:
                annual_aggregate_data[f"{f}_avg"] = annual_aggregate_data[f"{f}_sum"] / Decimal(str(annual_aggregate_data[f"{f}_count"]))
            else:
                annual_aggregate_data[f"{f}_avg"] = Decimal(0) if f != "observed_discharge" else None
        
        return aggregate_data, annual_aggregate_data
    
        