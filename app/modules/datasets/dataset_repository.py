from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete, true, union_all, literal
from sqlalchemy.orm import aliased

from app.models.dataset import Dataset
from app.models.dataset_time_series import DatasetTimeSeries as Timeseries
from app.models.normalized_time_series import NormalizedTimeSeries
from app.models.basin import Basin
from app.models.basin_parameter import BasinParameters
from app.models.dataset_project_relation import DatasetProjectRelation
from app.models.project import Project

from app.modules.datasets.schemas.dataset_data import DatasetStatus, DatasetTimeSeriesStatus

import uuid
from datetime import date, datetime, time, timezone

import logging


logger = logging.getLogger(__name__)

# Personal Notes :
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class DatasetRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def select_all(self) -> list[Dataset]:
        results = await self.db.execute(select(Dataset).where(Dataset.deleted_at.is_(None)).order_by(Dataset.created_at.desc()))
        return results.scalars().all()

    # Implement filter for where query
    def _apply_filters(self, stmt, filters: dict):
        if status := filters.get("status"):
            stmt = stmt.where(Dataset.status.in_(status))

        if resolution := filters.get("resolution"):
            stmt = stmt.where(Dataset.input_resolution.in_(resolution))

        if et_source := filters.get("et_source"):
            stmt = stmt.where(Dataset.et_source_type.in_(et_source))

        if basin_uid := filters.get("basin_uid"):
            stmt = stmt.where(Dataset.basin_uid.in_(basin_uid))

        if search := filters.get("search"):
            stmt = stmt.where(Dataset.name.ilike(f"%{search}%"))

        return stmt

    async def select_by_filter(self, filters: dict) -> list[tuple[Dataset, Basin, int]]:
        # Count non-deleted projects linked to each dataset (same rule as is_used_by_project)
        project_count_subq = (
            select(
                DatasetProjectRelation.dataset_uid,
                func.count(func.distinct(DatasetProjectRelation.project_uid)).label("total_project")
            )
            .join(Project, Project.uid == DatasetProjectRelation.project_uid)
            .where(DatasetProjectRelation.deleted_at.is_(None), Project.deleted_at.is_(None))
            .group_by(DatasetProjectRelation.dataset_uid)
            .subquery()
        )

        stmt = (
            select(Dataset, Basin, func.coalesce(project_count_subq.c.total_project, 0).label("project_count"))
            .outerjoin(Basin, Dataset.basin_uid == Basin.uid)
            .outerjoin(project_count_subq, Dataset.uid == project_count_subq.c.dataset_uid)
            .where(Dataset.deleted_at.is_(None))
        )
        stmt = self._apply_filters(stmt, filters)

        order_by = filters.get("order_by", "created_at")
        order = filters.get("order", "desc")
        order_column = getattr(Dataset, order_by, Dataset.created_at)

        if order.lower() == "desc":
            stmt = stmt.order_by(desc(order_column), desc(Dataset.uid))
        else:
            stmt = stmt.order_by(asc(order_column), asc(Dataset.uid))

        limit = filters.get("limit", 10)
        offset = filters.get("offset", 0)

        if limit != -1:
            stmt = stmt.offset(offset).limit(limit)

        results = await self.db.execute(stmt)
        return list(results.all())

    async def count_by_filter(self, filters: dict) -> int:
        stmt = select(func.count(Dataset.id)).where(Dataset.deleted_at.is_(None))
        stmt = self._apply_filters(stmt, filters)

        result = await self.db.execute(stmt)
        return result.scalar() or 0

    async def get_dataset_and_basin_by_uid(self, uid: uuid.UUID, for_update: bool = False) -> tuple[Dataset, Basin] | None:
        stmt = (
            select(Dataset, Basin)
            .join(Basin, Dataset.basin_uid == Basin.uid)
            .where(Dataset.uid == uid, Dataset.deleted_at.is_(None))
        )
        if for_update:
            # Lock only the dataset row, held until the caller commits
            stmt = stmt.with_for_update(of = Dataset)
        result = await self.db.execute(stmt)
        return result.first()

    async def is_used_by_project(self, dataset_uid: uuid.UUID) -> bool:
        """True while a non-deleted project is linked to the dataset."""
        stmt = select(
            select(DatasetProjectRelation.uid)
            .join(Project, Project.uid == DatasetProjectRelation.project_uid)
            .where(
                DatasetProjectRelation.dataset_uid == dataset_uid,
                DatasetProjectRelation.deleted_at.is_(None),
                Project.deleted_at.is_(None),
            )
            .exists()
        )
        return bool(await self.db.scalar(stmt))

    async def get_timeseries_by_dataset_uid(self, dataset_uid: uuid.UUID) -> list[Timeseries]:
        stmt = select(Timeseries).where(Timeseries.dataset_uid == dataset_uid)
        results = await self.db.execute(stmt)
        return list(results.scalars().all())

    async def insert_dataset(self, dataset: Dataset) -> Dataset:
        # Flush only: the caller commits once the whole creation (including file upload) succeeds
        self.db.add(dataset)
        await self.db.flush()
        await self.db.refresh(dataset)
        return dataset

    async def copy_timeseries(self, source_uid: uuid.UUID, target_uid: uuid.UUID) -> int:
        """Copy every timeseries :

            Copy each row of one dataset into another in a single INSERT ... SELECT.
            One statement reads one snapshot, so concurrent writes on the source never split the copy.
        """
        skipped = {"id", "uid", "dataset_uid", "created_at", "updated_at", "deleted_at"}
        columns = [c.name for c in Timeseries.__table__.columns if c.name not in skipped]
        source = (
            select(func.uuidv7(), literal(target_uid, Timeseries.__table__.c.dataset_uid.type), *[Timeseries.__table__.c[c] for c in columns])
            .where(Timeseries.dataset_uid == source_uid, Timeseries.deleted_at.is_(None))
        )
        stmt = Timeseries.__table__.insert().from_select(["uid", "dataset_uid", *columns], source)
        result = await self.db.execute(stmt)
        return result.rowcount

    async def commit(self) -> None:
        await self.db.commit()

    async def insert_timeseries_batch(self, timeseries_data: list[dict], history_record: dict | None = None):
        if not timeseries_data:
            return

        # Get dataset_uids and dates from the batch
        dataset_uids = list({data["dataset_uid"] for data in timeseries_data})
        # Timeseries dates are stored as UTC-midnight timestamps; match them explicitly so the
        # DB session timezone doesn't shift plain dates when Postgres casts them to timestamptz
        dates = list({
            datetime.combine(d, time.min, tzinfo = timezone.utc) if not isinstance(d, datetime) else d
            for d in (data["date"] for data in timeseries_data)
        })

        # Query existing timeseries for these datasets and dates
        stmt = select(Timeseries).where(
            Timeseries.dataset_uid.in_(dataset_uids),
            Timeseries.date.in_(dates)
        )
        result = await self.db.execute(stmt)
        existing_records = result.scalars().all()

        # Create a mapping (dataset_uid, date, period_index) -> record
        # Note: date from db is datetime, date from payload is date/datetime. Normalize to date string for comparison
        existing_map = {
            (
                str(r.dataset_uid),
                r.date.strftime("%Y-%m-%d") if isinstance(r.date, date) else str(r.date),
                r.period_index
            ): r
            for r in existing_records
        }

        new_objects = []
        # incoming uid -> uid of the existing row it updated, so the history points at a real row
        updated_uids = {}
        for data in timeseries_data:
            # Handle date format for matching
            d_val = data["date"]
            d_str = d_val.strftime("%Y-%m-%d") if isinstance(d_val, date) else str(d_val)
            key = (str(data["dataset_uid"]), d_str, data.get("period_index", 0))

            if key in existing_map:
                # A missing placeholder never overwrites a stored row (uploads merge into existing data)
                if data.get("status") == DatasetTimeSeriesStatus.MISSING.value:
                    continue
                # Update existing record
                existing = existing_map[key]
                updated_uids[data["uid"]] = existing.uid
                for k, v in data.items():
                    if k != "uid":  # Don't update primary uid
                        setattr(existing, k, v)
            else:
                # Insert new
                new_objects.append(Timeseries(**data))

        if new_objects:
            self.db.add_all(new_objects)

        if history_record:
            history_record = dict(history_record)
            if history_record.get("timeseries_uid") in updated_uids:
                history_record["timeseries_uid"] = updated_uids[history_record["timeseries_uid"]]
                history_record["input_type"] = "update"
            await self.insert_timeseries_history(history_record)

        # Flush only: the caller commits once the whole upload / input succeeds
        await self.db.flush()

    async def get_timeseries_by_uid(self, dataset_uid: uuid.UUID, timeseries_uid: uuid.UUID) -> Timeseries | None:
        stmt = select(Timeseries).where(Timeseries.uid == timeseries_uid, Timeseries.dataset_uid == dataset_uid)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_timeseries(self, row: Timeseries) -> None:
        await self.db.delete(row)
        await self.db.flush()

    async def delete_timeseries_outside_range(
        self, dataset_uid: uuid.UUID, start_date: datetime | None = None, end_date: datetime | None = None
    ) -> int:
        """Hard-delete a dataset's timeseries rows before start_date or after end_date; no range deletes every row.

            Input history linked to a deleted row goes with it (ON DELETE CASCADE).
        """
        stmt = delete(Timeseries).where(Timeseries.dataset_uid == dataset_uid)
        if start_date is not None and end_date is not None:
            stmt = stmt.where((Timeseries.date < start_date) | (Timeseries.date > end_date))
        result = await self.db.execute(stmt)
        return result.rowcount

    async def insert_timeseries_history(self, history_record: dict) -> None:
        from app.models.dataset_time_series_input_history import DatasetTimeSeriesInputHistory
        self.db.add(DatasetTimeSeriesInputHistory(**history_record))
        await self.db.flush()

    async def count_timeseries_by_status(self, dataset_uid: uuid.UUID, start_date: datetime, end_date: datetime) -> dict[str, int]:
        """Row count per timeseries status within the dataset date range"""
        stmt = (
            select(Timeseries.status, func.count())
            .where(
                Timeseries.dataset_uid == dataset_uid,
                Timeseries.date >= start_date,
                Timeseries.date <= end_date,
            )
            .group_by(Timeseries.status)
        )
        result = await self.db.execute(stmt)
        return {row_status: count for row_status, count in result.all()}

    async def update_dataset_status(self, dataset_uid: uuid.UUID, status: str) -> bool:
        stmt = (
            update(Dataset)
            .where(Dataset.uid == dataset_uid)
            .values(status=status)
        )
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount > 0

    async def get_dataset_with_basin_by_uid(self, uid: uuid.UUID) -> Dataset | None:
        stmt = (
            select(Dataset, Basin.avg_elevation_in_m, Basin.center_latitude)
            .outerjoin(Basin, Dataset.basin_uid == Basin.uid)
            .where(Dataset.uid == uid, Dataset.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        row = result.first()

        if not row:
            return None

        dataset = row[0]
        dataset.basin_elevation = row[1]
        dataset.basin_center_latitude = row[2]

        # Attach basin ET constants (None when the basin has no parameters row)
        dataset.basin_parameters = await self.db.scalar(
            select(BasinParameters)
            .where(BasinParameters.basin_uid == dataset.basin_uid, BasinParameters.deleted_at.is_(None))
            .limit(1)
        ) if dataset.basin_uid else None
        return dataset

    async def update_status(self, dataset_uid: uuid.UUID, status: str) -> bool:
        return await self.update_dataset_status(dataset_uid, status)

    async def queue_valid_for_normalization(self, dataset_uid: uuid.UUID) -> bool:
        """Move a dataset from valid to on-queue-normalization in one UPDATE query.

            Returns False when the dataset is no longer valid, e.g. a timeseries write moved it
            back to draft after the caller read it, so half-edited data is never queued.
        """
        stmt = (
            update(Dataset)
            # deleted_at: a delete committed after the caller's read must not be queued
            .where(Dataset.uid == dataset_uid, Dataset.status == DatasetStatus.VALID.value, Dataset.deleted_at.is_(None))
            .values(status = DatasetStatus.ON_QUEUE_NORMALIZATION.value)
        )
        result = await self.db.execute(stmt)
        await self.commit()
        return result.rowcount > 0

    async def insert_penman_data(self, dataset_uid: uuid.UUID, penman_data: dict):
        from app.models.dataset_penman_result import DatasetPenmanResult

        # Clear existing penman results for this dataset
        await self.db.execute(delete(DatasetPenmanResult).where(DatasetPenmanResult.dataset_uid == dataset_uid))

        objects_to_insert = []
        for date, data in penman_data.items():
            objects_to_insert.append(
                DatasetPenmanResult(
                    uid = uuid.uuid7(),
                    dataset_uid = dataset_uid,
                    result_date = date,
                    period_index = data.get('period_index', 1),
                    result_saturation_vapor_pressure = data.get('saturation_vapor_pressure'),
                    result_actual_vapor_pressure = data.get('actual_vapor_pressure'),
                    result_solar_declination_angle = data.get('solar_declanation_angle'),
                    result_sunset_hour_angle = data.get('sunset_hour_angle'),
                    result_extraterrestrial_radiation = data.get('extraterrestrial_radiation'),
                    result_solar_radiation = data.get('solar_radiation'),
                    result_sun_shine_hours = data.get('sun_shine_hours'),
                    result_sunlight_fraction = data.get('sunlight_fraction'),
                    result_net_solar_radiation = data.get('net_solar_radiation'),
                    result_net_short_wave_radiation = data.get('net_shortwave_radiation'),
                    result_clear_sky_radiation = data.get('clear_sky_radiation'),
                    result_net_longwave_radiation = data.get('net_longwave_radiation')
                )
            )

        if objects_to_insert:
            self.db.add_all(objects_to_insert)

        await self.db.commit()

    async def insert_normalized_aggregated_data(self, dataset_uid: uuid.UUID, normalized_data: dict):
        from app.models.normalized_time_series import NormalizedTimeSeries

        # Clear existing normalized data for this dataset
        await self.db.execute(delete(NormalizedTimeSeries).where(NormalizedTimeSeries.dataset_uid == dataset_uid))

        objects_to_insert = []
        for resolution, aggr_data in normalized_data.items():
            for month_key, periods in aggr_data.items():
                for p_idx, data in periods.items():
                    objects_to_insert.append(
                        NormalizedTimeSeries(
                            uid = uuid.uuid7(),
                            dataset_uid = dataset_uid,
                            date = data['date'],
                            period_index = data['period_index'],
                            resolution = resolution.value if hasattr(resolution, 'value') else resolution,
                            rainy_days = data['rainyday'],
                            rainfall_in_mm = data['rainfall'],
                            evapotranspiration_in_mm = data['evapotranspiration'],
                            sun_shine_hours = data['sun_shine_hours_avg'],
                            sunlight_fraction = data['sunlight_fraction_avg'],
                            solar_radiation = data['solar_radiation_avg'],
                            observed_discharge_q = data['observed_discharge_avg'],
                            total_days = data['total_days']
                        )
                    )

        if objects_to_insert:
            self.db.add_all(objects_to_insert)

        await self.db.commit()

    async def get_normalized_data_by_dataset_uid(self, dataset_uid: uuid.UUID | str):
        from app.models.normalized_time_series import NormalizedTimeSeries
        uid_val = uuid.UUID(str(dataset_uid)) if not isinstance(dataset_uid, uuid.UUID) else dataset_uid
        stmt = select(NormalizedTimeSeries).where(NormalizedTimeSeries.dataset_uid == uid_val).order_by(NormalizedTimeSeries.date.asc(), NormalizedTimeSeries.period_index.asc())
        results = await self.db.execute(stmt)
        return list(results.scalars().all())

    async def get_normalized_by_dataset_id_and_resolution(self, dataset_uid: uuid.UUID | str, resolution: str | None = None):
        from app.models.normalized_time_series import NormalizedTimeSeries
        uid_val = uuid.UUID(str(dataset_uid)) if not isinstance(dataset_uid, uuid.UUID) else dataset_uid
        stmt = (
            select(NormalizedTimeSeries)
            .where(
                NormalizedTimeSeries.dataset_uid == uid_val,
                NormalizedTimeSeries.deleted_at.is_(None)
            )
        )
        if resolution:
            stmt = stmt.where(NormalizedTimeSeries.resolution == resolution)
        stmt = stmt.order_by(NormalizedTimeSeries.date.asc(), NormalizedTimeSeries.period_index.asc())
        results = await self.db.execute(stmt)
        records = results.scalars().all()
        return [(i, {
            "date": r.date,
            "period_index": r.period_index,
            "total_days": r.total_days,
            "resolution": r.resolution,
            "raindays": r.rainy_days,
            "rainyday": r.rainy_days,
            "rainfall_in_mm": float(r.rainfall_in_mm) if r.rainfall_in_mm is not None else 0.0,
            "evapotranspiration_in_mm": float(r.evapotranspiration_in_mm) if r.evapotranspiration_in_mm is not None else 0.0,
            "sun_shine_hours": float(r.sun_shine_hours) if r.sun_shine_hours is not None else 0.0,
            "sunlight_fraction": float(r.sunlight_fraction) if r.sunlight_fraction is not None else 0.0,
            "solar_radiation": float(r.solar_radiation) if r.solar_radiation is not None else 0.0,
            "observed_discharge_q": float(r.observed_discharge_q) if r.observed_discharge_q is not None else None,
        }) for i, r in enumerate(records)]

    async def get_annual_normalized_by_dataset_id_and_resolution(self, dataset_uid: uuid.UUID | str, resolution: str = "annual"):
        if not dataset_uid:
            return {"rainfall_in_mm": 0.0}

        stmt = (
            select(func.avg(NormalizedTimeSeries.rainfall_in_mm))
            .where(
                NormalizedTimeSeries.dataset_uid == dataset_uid,
                NormalizedTimeSeries.resolution == resolution,
                NormalizedTimeSeries.deleted_at.is_(None)
            )
        )
        avg_rainfall = await self.db.scalar(stmt)
        if avg_rainfall is None:
            total_stmt = (
                select(func.sum(NormalizedTimeSeries.rainfall_in_mm))
                .where(
                    NormalizedTimeSeries.dataset_uid == dataset_uid,
                    NormalizedTimeSeries.resolution == "monthly",
                    NormalizedTimeSeries.deleted_at.is_(None)
                )
            )
            years_stmt = (
                select(func.count(func.distinct(func.date_trunc("year", NormalizedTimeSeries.date))))
                .where(
                    NormalizedTimeSeries.dataset_uid == dataset_uid,
                    NormalizedTimeSeries.resolution == "monthly",
                    NormalizedTimeSeries.deleted_at.is_(None)
                )
            )
            total_rain = await self.db.scalar(total_stmt)
            years_count = await self.db.scalar(years_stmt) or 1
            avg_rainfall = (float(total_rain) / max(years_count, 1)) if total_rain is not None else 0.0

        return {"rainfall_in_mm": float(avg_rainfall or 0.0)}

    async def get_datasets_for_automatic_normalization(self) -> list[Dataset]:
        from sqlalchemy import or_, and_
        from app.modules.datasets.schemas.dataset_data import DatasetStatus, NormalizationMode
        stmt = select(Dataset).where(
            Dataset.deleted_at.is_(None),
            or_(
                and_(
                    Dataset.status == DatasetStatus.VALID.value,
                    Dataset.normalization_mode == NormalizationMode.AUTOMATIC.value
                ),
                Dataset.status == DatasetStatus.ON_QUEUE_NORMALIZATION.value
            )
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_dataset_status_and_mode(self, dataset_uid: uuid.UUID, status: str, normalization_mode: str = None) -> bool:
        values = {"status": status}
        if normalization_mode:
            values["normalization_mode"] = normalization_mode

        if status == "normalized":
            values["normalized_at"] = func.now()

        stmt = (
            update(Dataset)
            .where(Dataset.uid == dataset_uid)
            .values(**values)
        )
        result = await self.db.execute(stmt)

        if status == "normalized":
            # Same transaction as the dataset status: projects waiting for this dataset become ready.
            # Project create/edit read the dataset FOR SHARE, so none can commit waiting_dataset after this.
            await self.db.execute(
                update(Project)
                .where(
                    Project.status == "waiting_dataset",
                    Project.deleted_at.is_(None),
                    Project.uid.in_(
                        select(DatasetProjectRelation.project_uid).where(
                            DatasetProjectRelation.dataset_uid == dataset_uid,
                            DatasetProjectRelation.deleted_at.is_(None),
                        )
                    ),
                )
                .values(status = "ready")
            )

        await self.db.commit()
        return result.rowcount > 0

    async def insert_normalization_history(self, dataset_uid: uuid.UUID, mode: str, old_status: str, process_status: str, comment: str | None = None):
        from app.models.dataset_normalization_history import DatasetNormalizationHistory

        # truncate comment if too long
        if comment and len(comment) > 500:
            comment = comment[:497] + "..."

        history_record = DatasetNormalizationHistory(
            dataset_uid=dataset_uid,
            mode=mode,
            old_status=old_status,
            process_status=process_status,
            comment=comment
        )
        self.db.add(history_record)
        await self.db.commit()

    async def get_dataset_summary(self) -> dict:
        has_project = (
            select(DatasetProjectRelation.uid)
            .join(Project, Project.uid == DatasetProjectRelation.project_uid)
            .where(
                DatasetProjectRelation.dataset_uid == Dataset.uid,
                DatasetProjectRelation.deleted_at.is_(None),
                Project.deleted_at.is_(None),
            )
            .exists()
        )
        normalizing = [DatasetStatus.ON_QUEUE_NORMALIZATION.value, DatasetStatus.NORMALIZING.value]
        stmt = (
            select(
                func.count(Dataset.uid).label("total_datasets"),
                # Only normalized datasets can be used for simulation
                func.count(Dataset.uid).filter(Dataset.status == DatasetStatus.NORMALIZED.value).label("total_ready_to_use"),
                # Datasets still needing data (none yet, or missing / invalid rows); kept under the existing API field name
                func.count(Dataset.uid).filter(Dataset.status.in_([DatasetStatus.DRAFT.value, DatasetStatus.INVALID.value])).label("total_validating"),
                func.count(Dataset.uid).filter(Dataset.status.in_(normalizing)).label("total_normalizing"),
                func.count(Dataset.uid).filter(has_project).label("total_datasets_with_project"),
            )
            .where(Dataset.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return dict(result.one()._mapping)
