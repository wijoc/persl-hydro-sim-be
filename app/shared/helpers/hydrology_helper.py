from decimal import Decimal

from app.modules.datasets.schemas.hydrology_data import FAO_ET_DEFAULTS


class HydrologyHelper:

    """ Get an ET constant from the dataset's basin parameters as Decimal, or the FAO standard value when not set. """
    @staticmethod
    def get_et_parameter(dataset, name: str) -> Decimal:
        basin_parameters = getattr(dataset, 'basin_parameters', None) if dataset is not None else None
        value = getattr(basin_parameters, name, None) if basin_parameters is not None else None
        if value is None:
            return FAO_ET_DEFAULTS[name]
        return Decimal(str(value))

    """ Get a method specific parameter (project_method_parameters) as float, or the default when not set. """
    @staticmethod
    def get_method_parameter(project: dict, method_name: str, parameter_key: str, default: float) -> float:
        method_parameters = project.get("method_parameters") or {}
        value = (method_parameters.get(method_name) or {}).get(parameter_key)
        return float(value) if value is not None else default

    """ Apply calibration parameter_change ([{"key": ..., "value": ...}]) on top of a project dict, returns a new project dict.
        IF keys found in base parameters : override them
        method specific keys override every method that will (or may read) them.
    """
    @staticmethod
    def apply_parameter_change(project: dict, parameter_change: list[dict] | None) -> dict:
        if not parameter_change:
            return project

        parameters = dict(project.get("parameters") or {})
        method_parameters = {method: dict(values) for method, values in (project.get("method_parameters") or {}).items()}
        for method in project.get("methods") or []:
            method_parameters.setdefault(getattr(method, "value", method), {})

        for item in parameter_change:
            key, value = item.get("key"), item.get("value")
            if key is None or value is None:
                continue

            if key in parameters:
                parameters[key] = value
            # Method parameters take precedence over base parameters in calculation, so override them too
            for values in method_parameters.values():
                if key in values or key not in parameters:
                    values[key] = value

        return {**project, "parameters": parameters, "method_parameters": method_parameters}

    """ Get basin area in km2,
        Stored as m2, recalculate to km2
    """
    @staticmethod
    def get_basin_area_in_km2(project: dict) -> float:
        basin_area = float(project.get('parameters', {}).get('basin_area_in_km2') or 0.0)
        if basin_area > 0:
            return basin_area

        basin_info = project.get('basin') or {}
        area_in_m2 = float(basin_info.get('area_in_m2') or 0.0) if isinstance(basin_info, dict) else 0.0
        if area_in_m2 <= 0:
            raise Exception("Basin area is not set, total run-off cannot be calculated")

        return area_in_m2 / 1_000_000.0

    """ Normalize a method name (enum or string) to lowercase without spaces, dashes, or underscores. """
    @staticmethod
    def _normalize_method_name(method_name: object) -> str:
        val = getattr(method_name, "value", method_name)
        return str(val).lower().replace(" ", "").replace("-", "").replace("_", "")

    """ Check if the method is NRECA. """
    @staticmethod
    def is_nreca(method_name: object) -> bool:
        return "nreca" in HydrologyHelper._normalize_method_name(method_name)

    """ Check if the method is FJ Mock. """
    @staticmethod
    def is_fj_mock(method_name: object) -> bool:
        cleaned_name = HydrologyHelper._normalize_method_name(method_name)
        return cleaned_name == "mock" or "fjmock" in cleaned_name

    """ Find the matching key in the in-memory results dictionary. """
    @staticmethod
    def find_method_key(in_memory_results: dict, method_type: str) -> object | None:
        for key in in_memory_results.keys():
            if method_type == "nreca" and HydrologyHelper.is_nreca(key):
                return key
            if method_type == "fj-mock" and HydrologyHelper.is_fj_mock(key):
                return key
        return None

    """ Extract total discharge values from calculation results data.
        Supports nested dictionary structure or list of records.
    """
    @staticmethod
    def extract_simulated_discharge(method_data: object) -> list[float | None]:
        if not method_data:
            return []

        simulated_values: list[float | None] = []

        # IF Results structured as nested dictionary by date and period
        if isinstance(method_data, dict):
            for _date_key, periods in method_data.items():
                if isinstance(periods, dict):
                    for _period_key, record in periods.items():
                        if isinstance(record, dict):
                            # Total run-off only (m3/s, same unit as observed), total discharge is mm/period
                            val = record.get("total_run_off")
                            simulated_values.append(float(val) if val is not None else None)
                        elif isinstance(record, (int, float, Decimal)):
                            simulated_values.append(float(record))
                elif isinstance(periods, (int, float, Decimal)):
                    simulated_values.append(float(periods))

        # IF Results structured as a list of records
        elif isinstance(method_data, list):
            for item in method_data:
                if isinstance(item, dict):
                    val = item.get("total_run_off")
                    simulated_values.append(float(val) if val is not None else None)
                elif isinstance(item, (int, float, Decimal)):
                    simulated_values.append(float(item))

        return simulated_values
