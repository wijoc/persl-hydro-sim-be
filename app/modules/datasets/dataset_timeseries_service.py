import uuid
import csv
import io
import datetime
from decimal import Decimal
from fastapi import HTTPException, status, UploadFile

from app.core.message_i18n import message

from app.models.dataset import Dataset
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.schemas.dataset_timeseries import DatasetTimeseriesInputRowRequest
from app.modules.datasets.schemas.dataset_response import DatasetDetailResponse
from app.modules.datasets.schemas.dataset_data import DatasetStatus, NormalizationMode, DatasetTimeSeriesStatus, InputResolution


class DatasetTimeseriesService:
    def __init__(self, dataset_repository: DatasetRepository):
        self.dataset_repository = dataset_repository


    def _resolve_upload_status(
        self,
        normalization_mode: str,
        is_all_rows_valid: bool,
        is_all_data_inputted: bool,
    ) -> str:
        """Return the next dataset status based on file-upload validation results."""
        if is_all_rows_valid and is_all_data_inputted:
            if normalization_mode == NormalizationMode.AUTOMATIC.value:
                return DatasetStatus.ON_QUEUE_NORMALIZATION.value
            elif normalization_mode == NormalizationMode.MANUAL.value:
                return DatasetStatus.PENDING.value
        elif is_all_rows_valid:
            # All rows parsed correctly but some were not written — partial upload
            return DatasetStatus.ON_QUEUE_VALIDATION.value
        # One or more rows are invalid — stay in draft until corrected
        return DatasetStatus.DRAFT.value


    async def _show_dataset(self, uid: uuid.UUID) -> DatasetDetailResponse:
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail="Dataset not found")
        dataset, basin = row

        timeseries_records = await self.dataset_repository.get_timeseries_by_dataset_uid(uid)
        mapped_timeseries = []
        for ts in timeseries_records:
            mapped_timeseries.append({
                "date": ts.date.isoformat() if ts.date else "",
                "rainfall_in_mm": ts.rainfall_in_mm,
                "evapotranspiration_in_mm": ts.evapotranspiration_in_mm,
                "temperature": {
                    "min": ts.temperature_min,
                    "max": ts.temperature_max,
                    "avg": ts.temperature_avg
                } if any(v is not None for v in (ts.temperature_min, ts.temperature_max, ts.temperature_avg)) else None,
                "humidity": {
                    "min": ts.humidity_percentage_min,
                    "max": ts.humidity_percentage_max,
                    "avg": ts.humidity_percentage_avg
                } if any(v is not None for v in (ts.humidity_percentage_min, ts.humidity_percentage_max, ts.humidity_percentage_avg)) else None,
                "wind_speed": {
                    "min": ts.wind_speed_min,
                    "max": ts.wind_speed_max,
                    "avg": ts.wind_speed_avg
                } if any(v is not None for v in (ts.wind_speed_min, ts.wind_speed_max, ts.wind_speed_avg)) else None,
                "pressure": {
                    "min": ts.pressure_min,
                    "max": ts.pressure_max,
                    "avg": ts.pressure_avg
                } if any(v is not None for v in (ts.pressure_min, ts.pressure_max, ts.pressure_avg)) else None,
                "solar_radiation": getattr(ts, "solar_radiation", ts.solar_radiation_avg),
                "sunlight_fraction": getattr(ts, "sunlight_fraction", ts.sunlight_fraction_avg),
                "sun_shine_hours": getattr(ts, "sun_shine_hours", getattr(ts, "sunshine_hours_avg", None)),
                "observed_discharge_q": ts.observed_discharge_q,
                "status": ts.status
            })

        normalized_records = await self.dataset_repository.get_normalized_data_by_dataset_uid(uid)
        normalized_data = None
        if normalized_records:
            monthly_data = []
            biweekly_data = []
            for record in normalized_records:
                record_dict = {
                    "date": record.date.isoformat() if record.date else "",
                    "period_index": record.period_index,
                    "resolution": record.resolution,
                    "rainy_days": record.rainy_days,
                    "rainfall_in_mm": record.rainfall_in_mm,
                    "evapotranspiration_in_mm": record.evapotranspiration_in_mm,
                    "temperature": getattr(record, "temperature", getattr(record, "temperature_avg", None)),
                    "humidity": getattr(record, "humidity", getattr(record, "humidity_percentage_avg", None)),
                    "wind_speed": getattr(record, "wind_speed", getattr(record, "wind_speed_avg", None)),
                    "pressure": getattr(record, "pressure", getattr(record, "pressure_avg", None)),
                    "solar_radiation": record.solar_radiation,
                    "sunlight_fraction": record.sunlight_fraction,
                    "sun_shine_hours": record.sun_shine_hours,
                    "observed_discharge_q": record.observed_discharge_q,
                    "total_days": record.total_days
                }
                if record.resolution == "monthly":
                    monthly_data.append(record_dict)
                elif record.resolution == "biweekly":
                    biweekly_data.append(record_dict)
            
            normalized_data = {
                "monthly": monthly_data
            }
            if biweekly_data or str(dataset.input_resolution).lower() in [InputResolution.DAILY.value, InputResolution.BIWEEKLY.value]:
                normalized_data["biweekly"] = biweekly_data
        elif str(dataset.status).lower() == DatasetStatus.NORMALIZED.value:
            normalized_data = {
                "monthly": [],
                "biweekly": [] if str(dataset.input_resolution).lower() in [InputResolution.DAILY.value, InputResolution.BIWEEKLY.value] else None
            }

        response_dict = {
            "uid": dataset.uid,
            "name": dataset.name,
            "et_source": dataset.et_source_type,
            "date_range": {
                "start": dataset.start_date.isoformat() if dataset.start_date else "",
                "end": dataset.end_date.isoformat() if dataset.end_date else ""
            },
            "resolution": dataset.input_resolution,
            "status": dataset.status,
            "basin": {
                "uid": basin.uid,
                "name": basin.name
            },
            "timeseries": mapped_timeseries,
            "normalized": normalized_data
        }
        return DatasetDetailResponse.model_validate(response_dict)


    async def input_dataset_timeseries(self, uid: uuid.UUID, data: DatasetTimeseriesInputRowRequest) -> DatasetDetailResponse:
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Dataset not found")
        
        dataset, basin = row

        # Validation based on input_resolution
        if dataset.input_resolution in ["daily", "biweekly"]:
            try:
                date_obj = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code = status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date format must be YYYY-MM-DD for daily or biweekly resolution")
        elif dataset.input_resolution == "monthly":
            try:
                date_obj = datetime.datetime.strptime(data.date, "%Y-%m").date()
            except ValueError:
                raise HTTPException(status_code = status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date format must be YYYY-MM for monthly resolution")
        else:
            date_obj = datetime.datetime.now().date()

        if dataset.input_resolution == "biweekly" and data.period_index is None:
            raise HTTPException(status_code = status.HTTP_422_UNPROCESSABLE_ENTITY, detail="periodIndex is required for biweekly resolution")
        
        if dataset.input_resolution == "daily" and data.rainy_days is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="rainyDays is required for daily resolution")
            
        if dataset.input_resolution in ["daily", "biweekly"] and data.rainfall is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="rainfall is required for daily or biweekly resolution")
            
        if dataset.input_resolution == "monthly" and data.observed_discharge is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="observedDischarge is required for monthly resolution")

        # Validation based on et_source_type
        if dataset.et_source_type == "manual" and data.evapotranspiration is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="evapotranspiration is required when et_source is manual")
            
        if dataset.et_source_type in ["penman-montheit", "penman-mod"] and data.penman is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="penman is required when et_source is penman-montheit or penman-mod")

        evapotranspiration_in_mm = None
        if data.evapotranspiration:
            if data.evapotranspiration.mode == "avg":
                evapotranspiration_in_mm = data.evapotranspiration.avg
            elif data.evapotranspiration.mode == "min_max":
                if data.evapotranspiration.min is not None and data.evapotranspiration.max is not None:
                    evapotranspiration_in_mm = (data.evapotranspiration.min + data.evapotranspiration.max) / Decimal(2)
        
        timeseries_uid = uuid.uuid4()
        
        timeseries_record = {
            "uid": timeseries_uid,
            "dataset_uid": uid,
            "date": date_obj,
            "period_index": data.period_index if data.period_index is not None else 0,
            "rainy_days": data.rainy_days if data.rainy_days is not None else 0,
            "rainfall_in_mm": data.rainfall,
            "observed_discharge_q": data.observed_discharge,
            "evapotranspiration_in_mm": evapotranspiration_in_mm,
            "status": DatasetTimeSeriesStatus.VALID.value,
            "temperature_avg": data.penman.temperature.avg if data.penman and data.penman.temperature.mode == "avg" else None,
            "temperature_min": data.penman.temperature.min if data.penman and data.penman.temperature.mode == "min_max" else None,
            "temperature_max": data.penman.temperature.max if data.penman and data.penman.temperature.mode == "min_max" else None,
            "humidity_percentage_avg": data.penman.humidity.avg if data.penman and data.penman.humidity.mode == "avg" else None,
            "humidity_percentage_min": data.penman.humidity.min if data.penman and data.penman.humidity.mode == "min_max" else None,
            "humidity_percentage_max": data.penman.humidity.max if data.penman and data.penman.humidity.mode == "min_max" else None,
            "wind_speed_avg": data.penman.wind_speed.avg if data.penman and data.penman.wind_speed.mode == "avg" else None,
            "wind_speed_min": data.penman.wind_speed.min if data.penman and data.penman.wind_speed.mode == "min_max" else None,
            "wind_speed_max": data.penman.wind_speed.max if data.penman and data.penman.wind_speed.mode == "min_max" else None,
            "pressure_avg": data.penman.pressure.avg if data.penman and data.penman.pressure.mode == "avg" else None,
            "pressure_min": data.penman.pressure.min if data.penman and data.penman.pressure.mode == "min_max" else None,
            "pressure_max": data.penman.pressure.max if data.penman and data.penman.pressure.mode == "min_max" else None,
            "solar_radiation_avg": data.penman.solar_radiation.avg if data.penman and data.penman.solar_radiation.mode == "avg" else None,
            "solar_radiation_min": data.penman.solar_radiation.min if data.penman and data.penman.solar_radiation.mode == "min_max" else None,
            "solar_radiation_max": data.penman.solar_radiation.max if data.penman and data.penman.solar_radiation.mode == "min_max" else None,
            "sunlight_fraction_avg": data.penman.sunlight_fraction.avg if data.penman and data.penman.sunlight_fraction.mode == "avg" else None,
            "sunlight_fraction_min": data.penman.sunlight_fraction.min if data.penman and data.penman.sunlight_fraction.mode == "min_max" else None,
            "sunlight_fraction_max": data.penman.sunlight_fraction.max if data.penman and data.penman.sunlight_fraction.mode == "min_max" else None,
        }

        history_uid = uuid.uuid4()
        history_record = {
            "uid": history_uid,
            "dataset_uid": uid,
            "timeseries_uid": timeseries_uid,
            "input_type": "add",
            "input_source": "form",
            "is_active": True
        }

        await self.dataset_repository.insert_timeseries_batch([timeseries_record], history_record)
        return await self._show_dataset(uid)


    def _detect_file_resolution(self, data_rows: list[list[str]]) -> str | None:
        if len(data_rows) < 2:
            return "monthly" # fallback

        try:
            date1 = datetime.datetime.strptime(data_rows[0][0].strip(), "%Y-%m-%d").date()
            date2 = datetime.datetime.strptime(data_rows[1][0].strip(), "%Y-%m-%d").date()
            diff = (date2 - date1).days
            if diff <= 1:
                return "daily"
            elif 10 <= diff <= 20:
                return "biweekly"
            elif 25 <= diff <= 35:
                return "monthly"
        except ValueError:
            pass

        try:
            datetime.datetime.strptime(data_rows[0][0].strip(), "%Y-%m").date()
            datetime.datetime.strptime(data_rows[1][0].strip(), "%Y-%m").date()
            return "monthly"
        except ValueError:
            pass
        
        return None


    def _parse_decimal(self, val: str) -> Decimal | None:
        val = val.strip() if val else ""
        if not val:
            return None
        try:
            return Decimal(val)
        except Exception:
            return None


    # Aggregate timeseries function
    def _aggregate_rows(self, data_rows: list[list[str]], source_res: str, target_res: str) -> dict:
        grouped = {}
        for row in data_rows:
            if not row or not row[0].strip():
                continue
            
            dt = None
            try:
                dt = datetime.datetime.strptime(row[0].strip(), "%Y-%m-%d").date()
            except ValueError:
                try:
                    dt = datetime.datetime.strptime(row[0].strip(), "%Y-%m").date()
                except ValueError:
                    continue

            if target_res == "monthly":
                key = (dt.year, dt.month)
            elif target_res == "biweekly":
                if source_res == "biweekly":
                    p_index = int(row[1]) if len(row) > 1 and row[1].strip() else 1
                else:
                    p_index = 1 if dt.day <= 15 else 2
                key = (dt.year, dt.month, p_index)
            else:
                key = dt

            if key not in grouped:
                grouped[key] = []
            
            numeric_row = [self._parse_decimal(v) if i > 1 else v for i, v in enumerate(row)]
            grouped[key].append(numeric_row)
            
        aggregated = {}
        for key, rows in grouped.items():
            if target_res == source_res and len(rows) == 1:
                aggregated[key] = rows[0]
                continue
            
            agg_row = [None] * 21
            agg_row[0] = rows[0][0]
            agg_row[1] = rows[0][1] if len(rows[0]) > 1 else 1
            
            # SUM for Rainy Days (2) and Rainfall (3)
            for idx in [2, 3]:
                vals = [r[idx] for r in rows if idx < len(r) and r[idx] is not None]
                agg_row[idx] = sum(vals) if vals else None
                
            # AVG for rest (4 to 20)
            for idx in range(4, 21):
                vals = [r[idx] for r in rows if idx < len(r) and r[idx] is not None]
                agg_row[idx] = sum(vals) / Decimal(len(vals)) if vals else None
                
            aggregated[key] = agg_row
            
        return aggregated


    # Generate expected keys from the spreadsheet
    def _generate_expected_keys(self, start_date: datetime.date, end_date: datetime.date, target_res: str) -> list:
        keys = []
        if not start_date or not end_date:
            return keys
            
        curr = start_date
        while curr <= end_date:
            if target_res == "monthly":
                key = (curr.year, curr.month)
                if key not in keys:
                    keys.append(key)
                if curr.month == 12:
                    curr = curr.replace(year=curr.year+1, month=1)
                else:
                    curr = curr.replace(month=curr.month+1)
            elif target_res == "biweekly":
                keys.append((curr.year, curr.month, 1))
                keys.append((curr.year, curr.month, 2))
                if curr.month == 12:
                    curr = curr.replace(year=curr.year+1, month=1)
                else:
                    curr = curr.replace(month=curr.month+1)
            else:
                keys.append(curr)
                curr += datetime.timedelta(days=1)
        return keys


    async def upload_dataset_timeseries(self, uid: uuid.UUID, file: UploadFile) -> DatasetDetailResponse:
        # Check if dataset exists
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("dataset_not_found"))
        dataset, _ = row

        # Check file encoding
        content = await file.read()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = "Invalid file encoding. Must be UTF-8")

        # Read file
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        
        # Check if file empty
        if len(rows) < 3:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = "File has no data rows or missing headers")

        # Get data rows, start from row 3
        data_rows = rows[2:]

        # Detect file resolution
        file_resolution = self._detect_file_resolution(data_rows)
        if not file_resolution:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = "Could not determine file resolution from dates")

        # Check dataset resolution
        if file_resolution == "biweekly" and dataset.input_resolution == "daily":
            raise HTTPException(status_code = status.HTTP_422_UNPROCESSABLE_ENTITY, detail = "Cannot upload biweekly file to daily dataset")
        if file_resolution == "monthly" and dataset.input_resolution in ["daily", "biweekly"]:
            raise HTTPException(status_code = status.HTTP_422_UNPROCESSABLE_ENTITY, detail = "Cannot upload monthly file to daily or biweekly dataset")
        
        # aggregate rows
        aggregated_rows = self._aggregate_rows(data_rows, file_resolution, dataset.input_resolution)

        # get expected keys from the file
        expected_keys = self._generate_expected_keys(dataset.start_date, dataset.end_date, dataset.input_resolution)

        has_missing = False
        has_invalid = False
        timeseries_records = []
        
        # Resolve ET Penman attributes function
        def resolve_penman_attributes(min_val, max_val, avg_val):
            if avg_val is not None: return avg_val
            if min_val is not None and max_val is not None: return (min_val + max_val) / Decimal(2)
            return None

        # Iterate over expected keys
        for key in expected_keys:
            row_data = aggregated_rows.get(key)
            is_missing = row_data is None
            is_invalid = False

            ts_date = None
            p_index = 1
            if dataset.input_resolution == "monthly":
                ts_date = datetime.date(key[0], key[1], 1)
            elif dataset.input_resolution == "biweekly":
                ts_date = datetime.date(key[0], key[1], 1 if key[2] == 1 else 16)
                p_index = key[2]
            else:
                ts_date = key

            timeseries_uid = uuid.uuid4()
            record = {
                "uid": timeseries_uid,
                "dataset_uid": uid,
                "date": ts_date,
                "period_index": p_index,
                "rainy_days": 0,
                "rainfall_in_mm": None,
                "observed_discharge_q": None,
                "evapotranspiration_in_mm": None,
                "temperature_min": None,
                "temperature_max": None,
                "temperature_avg": None,
                "humidity_percentage_min": None,
                "humidity_percentage_max": None,
                "humidity_percentage_avg": None,
                "wind_speed_min": None,
                "wind_speed_max": None,
                "wind_speed_avg": None,
                "wind_speed_height": None,
                "pressure_min": None,
                "pressure_max": None,
                "pressure_avg": None,
                "solar_radiation_min": None,
                "solar_radiation_max": None,
                "solar_radiation_avg": None,
                "sunlight_fraction_min": None,
                "sunlight_fraction_max": None,
                "sunlight_fraction_avg": None,
                "sunshine_hours_min": None,
                "sunshine_hours_max": None,
                "sunshine_hours_avg": None,
                "status": DatasetTimeSeriesStatus.MISSING.value if is_missing else DatasetTimeSeriesStatus.VALID.value
            }

            if not is_missing:
                # 0: Date, 1: Period index, 2: Rainy Days, 3: Rainfall, 4: Observed Discharge, 5: Evapotranspiration
                # 6,7,8: Temp min,max,avg
                # 9,10,11: Hum min,max,avg
                # 12,13,14: Wind min,max,avg
                # 15,16,17: Pressure min,max,avg
                # 18,19,20: Solar min,max,avg
                # 21,22,23: Sunlight fraction min,max,avg
                # 24,25,26: Sunshine hours min,max,avg
                # 27: Wind speed height
                
                # Safe access
                def get_val(idx):
                    return row_data[idx] if idx < len(row_data) else None

                record["rainy_days"] = int(get_val(2)) if get_val(2) is not None else 0
                record["rainfall_in_mm"] = get_val(3)
                record["observed_discharge_q"] = get_val(4)
                
                # Check et_source validations
                if dataset.et_source_type == "manual":
                    val = get_val(5)
                    if val is None:
                        is_invalid = True
                    record["evapotranspiration_in_mm"] = val
                
                elif dataset.et_source_type in ["penman-montheit", "penman-mod"]:
                    # map components
                    record["temperature_min"] = get_val(6)
                    record["temperature_max"] = get_val(7)
                    record["temperature_avg"] = resolve_penman_attributes(get_val(6), get_val(7), get_val(8))
                    
                    record["humidity_percentage_min"] = get_val(9)
                    record["humidity_percentage_max"] = get_val(10)
                    record["humidity_percentage_avg"] = resolve_penman_attributes(get_val(9), get_val(10), get_val(11))
                    
                    record["wind_speed_min"] = get_val(12)
                    record["wind_speed_max"] = get_val(13)
                    record["wind_speed_avg"] = resolve_penman_attributes(get_val(12), get_val(13), get_val(14))
                    
                    record["pressure_min"] = get_val(15)
                    record["pressure_max"] = get_val(16)
                    record["pressure_avg"] = resolve_penman_attributes(get_val(15), get_val(16), get_val(17))
                    
                    record["solar_radiation_min"] = get_val(18)
                    record["solar_radiation_max"] = get_val(19)
                    record["solar_radiation_avg"] = resolve_penman_attributes(get_val(18), get_val(19), get_val(20))
                    
                    record["sunlight_fraction_min"] = get_val(21)
                    record["sunlight_fraction_max"] = get_val(22)
                    record["sunlight_fraction_avg"] = resolve_penman_attributes(get_val(21), get_val(22), get_val(23))
                    
                    record["sunshine_hours_min"] = get_val(24)
                    record["sunshine_hours_max"] = get_val(25)
                    record["sunshine_hours_avg"] = resolve_penman_attributes(get_val(24), get_val(25), get_val(26))
                    
                    record["wind_speed_height"] = get_val(27)
                    
                    # required check
                    has_radiation_source = record["solar_radiation_avg"] is not None or \
                                           record["sunlight_fraction_avg"] is not None or \
                                           record["sunshine_hours_avg"] is not None
                    
                    if record["temperature_avg"] is None or record["wind_speed_avg"] is None or \
                       record["humidity_percentage_avg"] is None or record["pressure_avg"] is None or \
                       not has_radiation_source or \
                       record["rainfall_in_mm"] is None:
                        is_invalid = True

                if is_invalid:
                    record["status"] = DatasetTimeSeriesStatus.INVALID.value

            if is_missing:
                has_missing = True
            if is_invalid:
                has_invalid = True
                
            timeseries_records.append(record)

        # Insert timeseries History
        history_uid = uuid.uuid4()
        history_record = {
            "uid": history_uid,
            "dataset_uid": uid,
            "timeseries_uid": None, # batch upload has many timeseries
            "input_type": "add",
            "input_source": "upload",
            "is_active": True
        }

        # Upsert timeseries
        if timeseries_records:
            await self.dataset_repository.insert_timeseries_batch(timeseries_records, history_record)
        
        new_status = self._resolve_upload_status(
            dataset.normalization_mode,
            is_all_rows_valid=not has_invalid,
            is_all_data_inputted=not has_missing
        )
            
        if new_status != dataset.status:
            await self.dataset_repository.update_dataset_status(uid, new_status)

        return await self._show_dataset(uid)
