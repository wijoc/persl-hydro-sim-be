from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, asc, func, update, delete, true, union_all, literal
from sqlalchemy.orm import aliased

from app.models.dataset import Dataset
from app.models.dataset_time_series import DatasetTimeSeries as Timeseries
from app.models.basin import Basin

import uuid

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
    
    def _apply_filters(self, stmt, filters: dict):
        if status := filters.get("status"):
            stmt = stmt.where(Dataset.status.in_(status))
            
        if resolution := filters.get("resolution"):
            stmt = stmt.where(Dataset.input_resolution.in_(resolution))
            
        if et_source := filters.get("et_source"):
            stmt = stmt.where(Dataset.et_source_type.in_(et_source))
            
        if search := filters.get("search"):
            stmt = stmt.where(Dataset.name.ilike(f"%{search}%"))
            
        return stmt

    async def select_by_filter(self, filters: dict) -> list[Dataset]:
        stmt = select(Dataset).where(Dataset.deleted_at.is_(None))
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
        return list(results.scalars().all())

    async def count_by_filter(self, filters: dict) -> int:
        stmt = select(func.count(Dataset.id)).where(Dataset.deleted_at.is_(None))
        stmt = self._apply_filters(stmt, filters)
            
        result = await self.db.execute(stmt)
        return result.scalar() or 0

    async def get_dataset_and_basin_by_uid(self, uid: uuid.UUID) -> tuple[Dataset, Basin] | None:
        stmt = (
            select(Dataset, Basin)
            .join(Basin, Dataset.basin_uid == Basin.uid)
            .where(Dataset.uid == uid, Dataset.deleted_at.is_(None))
        )
        result = await self.db.execute(stmt)
        return result.first()

    async def get_timeseries_by_dataset_uid(self, dataset_uid: uuid.UUID) -> list[Timeseries]:
        stmt = select(Timeseries).where(Timeseries.dataset_uid == dataset_uid)
        results = await self.db.execute(stmt)
        return list(results.scalars().all())

    async def insert_dataset(self, dataset: Dataset) -> Dataset:
        self.db.add(dataset)
        await self.db.commit()
        await self.db.refresh(dataset)
        return dataset
        
    async def insert_timeseries_batch(self, timeseries_data: list[dict], history_record: dict | None = None):
        if not timeseries_data:
            return
            
        # Get dataset_uids and dates from the batch
        dataset_uids = list({data["dataset_uid"] for data in timeseries_data})
        dates = list({data["date"] for data in timeseries_data})
        
        # Query existing timeseries for these datasets and dates
        stmt = select(Timeseries).where(
            Timeseries.dataset_uid.in_(dataset_uids),
            Timeseries.date.in_(dates)
        )
        result = await self.db.execute(stmt)
        existing_records = result.scalars().all()
        
        # Create a mapping (dataset_uid, date, periode_index) -> record
        # Note: date from db is datetime, date from payload is date/datetime. Normalize to date string for comparison
        existing_map = {
            (
                str(r.dataset_uid), 
                r.date.strftime("%Y-%m-%d") if isinstance(r.date, datetime) else str(r.date),
                r.periode_index
            ): r
            for r in existing_records
        }
        
        new_objects = []
        for data in timeseries_data:
            # Handle date format for matching
            d_val = data["date"]
            d_str = d_val.strftime("%Y-%m-%d") if isinstance(d_val, (datetime, datetime.date)) else str(d_val)
            key = (str(data["dataset_uid"]), d_str, data.get("periode_index", 0))
            
            if key in existing_map:
                # Update existing record
                existing = existing_map[key]
                for k, v in data.items():
                    if k != "uid":  # Don't update primary uid
                        setattr(existing, k, v)
            else:
                # Insert new
                new_objects.append(Timeseries(**data))
                
        if new_objects:
            self.db.add_all(new_objects)
        
        if history_record:
            from app.models.dataset_time_series_input_history import DatasetTimeSeriesInputHistory
            history_object = DatasetTimeSeriesInputHistory(**history_record)
            self.db.add(history_object)
            
        await self.db.commit()

    async def update_dataset_status(self, dataset_uid: uuid.UUID, status: str) -> bool:
        stmt = (
            update(Dataset)
            .where(Dataset.uid == dataset_uid)
            .values(status=status)
        )
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount > 0