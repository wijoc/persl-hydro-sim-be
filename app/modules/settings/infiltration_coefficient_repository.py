from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, asc, text, update, insert, delete

import uuid
from decimal import Decimal

from app.models.basin_infiltration_coefficient_matrix import BasinInfiltrationCoefficientMatrix
from app.models.basin_soil_type import BasinSoilType
from app.models.basin_land_usage import BasinLandUsage

import logging

logger = logging.getLogger(__name__)


# Personal Notes :
# 1. use prefix : select if function return data list
# 2. use prefix : get if function return single data
class InfiltrationCoefficientRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _active_matrix_stmt(self, *columns):
        # Only rows whose soil type and land usage are not soft deleted
        return (
            select(*columns)
            .join(BasinSoilType, BasinSoilType.uid == BasinInfiltrationCoefficientMatrix.soil_type_uid)
            .join(BasinLandUsage, BasinLandUsage.uid == BasinInfiltrationCoefficientMatrix.land_usage_uid)
            .where(BasinSoilType.deleted_at.is_(None), BasinLandUsage.deleted_at.is_(None))
        )

    async def select_all_infiltration_coefficients(self) -> list[dict]:
        stmt = self._active_matrix_stmt(
            BasinInfiltrationCoefficientMatrix.soil_type_uid,
            BasinSoilType.name.label("soil_type_name"),
            BasinInfiltrationCoefficientMatrix.land_usage_uid,
            BasinLandUsage.name.label("land_usage_name"),
            BasinInfiltrationCoefficientMatrix.infiltration_coefficient,
        ).order_by(
            asc(BasinSoilType.created_at), asc(BasinSoilType.uid),
            asc(BasinLandUsage.created_at), asc(BasinLandUsage.uid),
        )
        result = await self.db.execute(stmt)
        return [dict(row) for row in result.mappings().all()]

    async def select_active_matrix_rows(self) -> list[BasinInfiltrationCoefficientMatrix]:
        stmt = self._active_matrix_stmt(BasinInfiltrationCoefficientMatrix).order_by(asc(BasinInfiltrationCoefficientMatrix.id))
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def select_active_soil_type_uids(self, uids: set[uuid.UUID]) -> set[uuid.UUID]:
        stmt = select(BasinSoilType.uid).where(BasinSoilType.uid.in_(uids), BasinSoilType.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return set(result.scalars().all())

    async def select_active_land_usage_uids(self, uids: set[uuid.UUID]) -> set[uuid.UUID]:
        stmt = select(BasinLandUsage.uid).where(BasinLandUsage.uid.in_(uids), BasinLandUsage.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return set(result.scalars().all())

    async def lock_matrix_table(self) -> None:
        # Serialize concurrent syncs until commit (readers are not blocked), the (soil, land) index is not unique
        await self.db.execute(text("LOCK TABLE basin_infiltration_coefficient_matrix IN SHARE ROW EXCLUSIVE MODE"))

    async def delete_matrix_rows(self, ids: list[int]) -> None:
        if not ids:
            return
        await self.db.execute(delete(BasinInfiltrationCoefficientMatrix).where(BasinInfiltrationCoefficientMatrix.id.in_(ids)))

    async def update_matrix_rows(self, rows: list[dict]) -> None:
        # Bulk update by primary key : [{"id": ..., "infiltration_coefficient": ...}]
        if not rows:
            return
        await self.db.execute(update(BasinInfiltrationCoefficientMatrix), rows)

    async def insert_matrix_rows(self, rows: list[dict]) -> None:
        # [{"soil_type_uid": ..., "land_usage_uid": ..., "infiltration_coefficient": ...}]
        if not rows:
            return
        await self.db.execute(insert(BasinInfiltrationCoefficientMatrix), rows)
