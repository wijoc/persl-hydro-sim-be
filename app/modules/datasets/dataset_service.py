import uuid
from fastapi import HTTPException, status

import uuid
from datetime import datetime, timezone
from decimal import Decimal
import math


from app.core.message_i18n import message

# from app.modules.datasets.schemas.dataset_data import NormalizationMode
from app.modules.datasets.schemas.dataset_response import DatasetDetailResponse
from app.modules.datasets.dataset_repository import DatasetRepository

from app.modules.datasets.schemas.dataset_request import DatasetFilter
from app.modules.datasets.schemas.dataset_response import DatasetResponse, DatasetSummaryResponse
from app.modules.datasets.schemas.dataset_data import DatasetStatus, DatasetTimeSeriesStatus, ETSource, InputResolution, MAX_DATASET_YEARS

from app.shared.schemas import PaginationResponse
from app.shared.utils.string_util import StringUtil

from app.modules.datasets.schemas.dataset_create import DatasetCreateRequest, DatasetBaseResponse, DatasetCreateResponse, DatasetDuplicateRequest, DatasetUpdateRequest, DatasetUpdateResponse
from app.models.dataset import Dataset
from app.modules.datasets.dataset_timeseries_service import DatasetTimeseriesService
from app.modules.datasets.schemas.dataset_timeseries import DatasetTimeseriesInputRowRequest

from app.modules.basins.basin_repository import BasinRepository

import logging
logger = logging.getLogger(__name__)

class DatasetService:
    def __init__(self, dataset_repository: DatasetRepository, basin_repository: BasinRepository):
        self.dataset_repository = dataset_repository
        self.basin_repository = basin_repository

    async def create_dataset(self, data: DatasetCreateRequest) -> DatasetCreateResponse:
        # Check if the basin exists before creating the dataset
        basin = await self.basin_repository.get_by_uid(data.basin_id)
        if not basin:
            raise HTTPException(
                status_code = status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail = {"message": message("basins.not_found"), "errors": {"basinId": [message("basins.not_found")]}},
            )

        # Create dataset database record
        dataset = Dataset(
            uid = uuid.uuid7(),
            name = data.name,
            basin_uid = data.basin_id,
            start_date = data.start_date,
            end_date = data.end_date,
            input_resolution = data.resolution,
            normalization_mode = data.normalization_mode,
            et_source_type = data.et_source,
            status = DatasetStatus.DRAFT.value
        )

        created_dataset = await self.dataset_repository.insert_dataset(dataset)

        # Process the uploaded file to populate timeseries. The dataset is only flushed so far,
        # so a rejected file rolls the whole creation back instead of leaving an orphan draft.
        file_uploaded = bool(data.file and data.file.filename)
        if file_uploaded:
            timeseries_service = DatasetTimeseriesService(self.dataset_repository)
            await timeseries_service.upload_dataset_timeseries(created_dataset.uid, data.file)

        await self.dataset_repository.commit()

        return DatasetCreateResponse(
            uid = created_dataset.uid,
            name = created_dataset.name,
            file_uploaded = file_uploaded
        )

    async def duplicate_dataset(self, uid: uuid.UUID, data: DatasetDuplicateRequest) -> DatasetBaseResponse:
        # Lock the source so its range or rows can't change between reading it and copying its rows
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid, for_update = True)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("datasets.not_found"))
        source, _ = row

        copy_suffix = " (copy)"
        dataset = Dataset(
            uid = uuid.uuid7(),
            name = data.name or source.name[:255 - len(copy_suffix)] + copy_suffix,
            basin_uid = source.basin_uid,
            start_date = source.start_date,
            end_date = source.end_date,
            input_resolution = source.input_resolution,
            normalization_mode = source.normalization_mode,
            et_source_type = source.et_source_type,
            status = DatasetStatus.DRAFT.value
        )
        created_dataset = await self.dataset_repository.insert_dataset(dataset)

        # A copy always starts as a draft, also with rows; validation takes it out of draft
        if data.include_timeseries:
            await self.dataset_repository.copy_timeseries(source.uid, created_dataset.uid)

        await self.dataset_repository.commit()

        return DatasetBaseResponse(
            uid = created_dataset.uid,
            name = created_dataset.name
        )

    # Fields PATCH applies per dataset status (request field name -> Dataset column). Any other field sent is ignored.
    # Locked statuses (on-queue-normalization, normalizing, normalized) are rejected with 409 before this is read.
    _ALL_FIELDS = {
        "name": "name",
        "basin_id": "basin_uid",
        "normalization_mode": "normalization_mode",
        "start_date": "start_date",
        "end_date": "end_date",
        "resolution": "input_resolution",
        "et_source": "et_source_type",
    }
    _NAME_BASIN_MODE = ("name", "basin_id", "normalization_mode")
    EDITABLE_FIELDS: dict[str, tuple[str, ...]] = {
        DatasetStatus.DRAFT.value: tuple(_ALL_FIELDS),
        DatasetStatus.INVALID.value: _NAME_BASIN_MODE,
        DatasetStatus.ERROR_NORMALIZATION.value: _NAME_BASIN_MODE,
        # valid is always manual (validate queues automatic datasets straight away) and waits for /normalize
        DatasetStatus.VALID.value: ("name",),
    }
    # Changing these changes the normalized output (Penman-Monteith ET uses the basin location),
    # so the dataset goes back to draft and has to pass validate again
    _REVALIDATE_FIELDS = ("basin_id", "normalization_mode")

    async def update_dataset(self, uid: uuid.UUID, data: DatasetUpdateRequest) -> DatasetUpdateResponse:
        """Edit a dataset; never moves it forward. Only validate and normalize take it to valid or the queue.

        draft: every field. Resolution changed -> every timeseries row is deleted (stored period dates no longer fit);
        date range changed -> rows outside the new range are deleted. Stays draft.
        invalid / normalization-error: name, basin, normalization mode. Basin or mode changed -> draft.
        valid: name only, stays valid.
        """
        # Same row lock and 409 rule as timeseries writes, so an edit can't race an upload, validate or the scheduler
        timeseries_service = DatasetTimeseriesService(self.dataset_repository)
        dataset, _ = await timeseries_service._get_editable_dataset(uid, locked_message = "datasets.edit_locked")

        allowed = self.EDITABLE_FIELDS.get(dataset.status, ("name",))
        sent = data.sent()
        changes = {
            field: value for field, value in sent.items()
            if field in allowed and value != self._current_value(dataset, field)
        }

        if "basin_id" in changes and not await self.basin_repository.get_by_uid(changes["basin_id"]):
            raise HTTPException(
                status_code = status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail = {"message": message("basins.not_found"), "errors": {"basinId": [message("basins.not_found")]}},
            )

        if "start_date" in changes or "end_date" in changes:
            start = changes.get("start_date", dataset.start_date.date())
            end = changes.get("end_date", dataset.end_date.date())
            # Same 1 to MAX_DATASET_YEARS whole-years rule as create; only one of the two dates may have been sent
            if not 1 <= end.year - start.year + 1 <= MAX_DATASET_YEARS:
                error = message("datasets.date_range_years").format(max = MAX_DATASET_YEARS)
                raise HTTPException(
                    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail = {"message": error, "errors": {"endDate": [error]}},
                )

        for field, value in changes.items():
            if field in ("start_date", "end_date"):
                # Stored as timestamptz at midnight UTC, like create and the seeders
                value = datetime.combine(value, datetime.min.time(), tzinfo = timezone.utc)
            setattr(dataset, self._ALL_FIELDS[field], value)

        if "resolution" in changes:
            await self.dataset_repository.delete_timeseries_outside_range(dataset.uid)
        elif "start_date" in changes or "end_date" in changes:
            # Whole years in and out, so only whole years of rows are dropped, never part of a period
            await self.dataset_repository.delete_timeseries_outside_range(
                dataset.uid, *DatasetTimeseriesService._period_range(dataset)
            )

        if any(field in changes for field in self._REVALIDATE_FIELDS):
            dataset.status = DatasetStatus.DRAFT.value

        await self.dataset_repository.commit()
        return DatasetUpdateResponse(uid = dataset.uid, name = dataset.name, status = dataset.status)

    _DELETE_LOCKED_STATUSES = (DatasetStatus.ON_QUEUE_NORMALIZATION.value, DatasetStatus.NORMALIZING.value)

    async def delete_dataset(self, uid: uuid.UUID) -> None:
        """Soft delete; refused while normalization is queued or running, or while a project uses the dataset."""
        # Row lock until commit: project create/edit read the dataset FOR SHARE and normalization queues it
        # with a conditional UPDATE, so neither can link or queue it between these checks and the delete
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid, for_update = True)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("datasets.not_found"))
        dataset, _ = row
        if dataset.status in self._DELETE_LOCKED_STATUSES:
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("datasets.delete_normalizing"))
        if await self.dataset_repository.is_used_by_project(uid):
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("datasets.delete_in_use"))
        dataset.deleted_at = datetime.now(timezone.utc)
        await self.dataset_repository.commit()

    @staticmethod
    def _current_value(dataset: Dataset, field: str):
        value = getattr(dataset, DatasetService._ALL_FIELDS[field])
        # Request dates are plain dates; the columns are timestamptz
        return value.date() if field in ("start_date", "end_date") else value

    async def get_all_dataset(self, query_params: DatasetFilter) -> tuple[list[DatasetResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns
        allowed_order_by = {"created_at", "name", "status"}
        allowed_order = {"asc", "desc"}

        # Sanitize and set default 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order.lower() in allowed_order else "desc"

        safe_filters = {
            "order": order,
            "order_by": order_by,
            "search": query_params.search.strip() if query_params.search else None
        }

        if query_params.limit != -1:
            safe_filters["limit"] = query_params.limit
            safe_filters["offset"] = query_params.offset
        # logger.debug("safe_filters => %s", safe_filters)

        # prepare status filter
        if status_filters := StringUtil.get_valid_enum_values(query_params.status, DatasetStatus):
            safe_filters["status"] = status_filters

        # prepare input resolution filter
        if resolution_filters := StringUtil.get_valid_enum_values(query_params.resolution, InputResolution):
            safe_filters["resolution"] = resolution_filters

        # prepare et source filter
        if et_source_filters := StringUtil.get_valid_enum_values(query_params.et_source, ETSource):
            safe_filters["et_source"] = et_source_filters

        # prepare basin filter
        if query_params.basin:
            safe_filters["basin_uid"] = [b.strip() for b in query_params.basin.split(",") if b.strip()]

        # Sanitize filter view
        allowed_view = {'overview'}
        view = query_params.view if query_params.view in allowed_view else 'overview'

        total_items = await self.dataset_repository.count_by_filter(safe_filters)
        datasets = await self.dataset_repository.select_by_filter(safe_filters)

        # Use model_validate to convert SQLAlchemy models to Pydantic schemas,
        # handling date ranges which might need special logic or direct mapping depending on how DatasetResponse is defined.
        # In dataset_response.py, DateRange has start/end strings.
        response_items = []
        for ds, basin, project_count in datasets:
            ds_dict = ds.__dict__
            ds_dict["project_count"] = project_count
            ds_dict["resolution"] = ds.input_resolution
            ds_dict["et_source"] = ds.et_source_type
            ds_dict["date_range"] = {
                "start": ds.start_date.isoformat() if ds.start_date else "",
                "end": ds.end_date.isoformat() if ds.end_date else ""
            }
            if basin:
                ds_dict["basin"] = {
                    "uid": basin.uid,
                    "name": basin.name
                }
            response_items.append(DatasetResponse.model_validate(ds_dict))

        limit = query_params.limit if query_params.limit > 0 else max(total_items, 1)
        total_pages = math.ceil(total_items / limit) if total_items > 0 else 1

        meta = PaginationResponse(
            page = query_params.page,
            page_size = limit,
            total_pages = total_pages,
            total_results = total_items
        )
        return response_items, meta

    async def show_dataset(self, uid: uuid.UUID) -> DatasetDetailResponse:
        row = await self.dataset_repository.get_dataset_and_basin_by_uid(uid)
        if not row:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Dataset not found")

        dataset, basin = row

        # get timeseries
        timeseries_records = await self.dataset_repository.get_timeseries_by_dataset_uid(uid)

        # map timeseries
        mapped_timeseries = []
        for ts in timeseries_records:
            mapped_timeseries.append({
                # Missing placeholders have nothing to delete, so they expose no uid
                "uid": None if ts.status == DatasetTimeSeriesStatus.MISSING.value else ts.uid,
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
            "normalization_mode": dataset.normalization_mode,
            "status": dataset.status,
            "basin": {
                "uid": basin.uid,
                "name": basin.name
            },
            "timeseries": mapped_timeseries,
            "normalized": normalized_data
        }

        return DatasetDetailResponse.model_validate(response_dict)

    async def trigger_normalization_on_demand(self, uid: uuid.UUID, background_tasks):
        from app.modules.datasets.schemas.dataset_data import NormalizationMode
        dataset = await self.dataset_repository.get_dataset_with_basin_by_uid(uid)
        if not dataset:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = "Dataset not found")

        # Validation for on-demand
        if dataset.normalization_mode != NormalizationMode.MANUAL.value:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("datasets.normalize_automatic"))
        if dataset.status != DatasetStatus.VALID.value:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("datasets.normalize_not_valid").format(status = dataset.status))

        old_status = dataset.status.value if hasattr(dataset.status, "value") else str(dataset.status)
        if not await self.dataset_repository.queue_valid_for_normalization(uid):
            # A timeseries write moved it out of valid since the check above
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("datasets.normalize_not_valid").format(status = DatasetStatus.DRAFT.value))

        try:
            # Spawn job via TaskManager so it is registered for monitoring, pause, resume, and stop
            from app.core.scheduler import run_normalization_job
            from app.core.task_manager import task_manager
            task_manager.spawn("normalization", uid, run_normalization_job, uid, mode=NormalizationMode.MANUAL.value, old_status=old_status)
        except Exception:
            # Fallback to standard BackgroundTasks if TaskManager is not available
            from app.modules.datasets.evapotranspiration_service import EvapotranspirationService
            et_service = EvapotranspirationService(self.dataset_repository, self.basin_repository)
            background_tasks.add_task(et_service.run_normalization, uid, mode=NormalizationMode.MANUAL.value, old_status=old_status)

        return True

    async def process_automatic_normalizations(self, background_tasks):
        from app.modules.datasets.schemas.dataset_data import NormalizationMode
        datasets = await self.dataset_repository.get_datasets_for_automatic_normalization()

        if not datasets:
            return

        from app.modules.datasets.evapotranspiration_service import EvapotranspirationService
        et_service = EvapotranspirationService(self.dataset_repository, self.basin_repository)

        for dataset in datasets:
            old_status = dataset.status
            # Queue valid datasets; skip one a timeseries write moved out of valid since the select
            if dataset.status != DatasetStatus.ON_QUEUE_NORMALIZATION.value:
                if not await self.dataset_repository.queue_valid_for_normalization(dataset.uid):
                    continue
            background_tasks.add_task(et_service.run_normalization, dataset.uid, mode=NormalizationMode.AUTOMATIC.value, old_status = old_status)

    async def get_dataset_summary(self) -> DatasetSummaryResponse:
        summary = await self.dataset_repository.get_dataset_summary()
        return DatasetSummaryResponse.model_validate(summary)