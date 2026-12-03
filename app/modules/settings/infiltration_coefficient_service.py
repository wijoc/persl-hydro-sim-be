from fastapi.exceptions import RequestValidationError

from app.modules.settings.infiltration_coefficient_repository import InfiltrationCoefficientRepository
from app.modules.settings.schemas import InfiltrationCoefficientSyncRequest, InfiltrationCoefficientResponse

import logging


logger = logging.getLogger(__name__)


class InfiltrationCoefficientService:
    def __init__(self, repository: InfiltrationCoefficientRepository) -> None:
        self.repository = repository

    async def get_all_infiltration_coefficients(self) -> list[InfiltrationCoefficientResponse]:
        rows = await self.repository.select_all_infiltration_coefficients()
        return [InfiltrationCoefficientResponse.model_validate(row) for row in rows]

    async def sync_infiltration_coefficients(self, body: InfiltrationCoefficientSyncRequest) -> list[InfiltrationCoefficientResponse]:
        # Validate every item first and collect all errors
        soil_type_uids = {item.soil_type_uid for item in body.coefficients}
        land_usage_uids = {item.land_usage_uid for item in body.coefficients}
        active_soil_type_uids = await self.repository.select_active_soil_type_uids(soil_type_uids)
        active_land_usage_uids = await self.repository.select_active_land_usage_uids(land_usage_uids)

        errors = []
        incoming = {}
        for index, item in enumerate(body.coefficients):
            loc = ("body", "coefficients", index)
            pair = (item.soil_type_uid, item.land_usage_uid)

            if item.soil_type_uid not in active_soil_type_uids:
                errors.append({"type": "value_error", "loc": loc + ("soilTypeUid",), "msg": "Value error, soil type not found", "input": str(item.soil_type_uid)})
            if item.land_usage_uid not in active_land_usage_uids:
                errors.append({"type": "value_error", "loc": loc + ("landUsageUid",), "msg": "Value error, land usage not found", "input": str(item.land_usage_uid)})
            if pair in incoming:
                errors.append({"type": "value_error", "loc": loc, "msg": "Value error, duplicate soil type and land usage pair", "input": None})
                continue

            incoming[pair] = item.infiltration_coefficient

        if errors:
            raise RequestValidationError(errors)

        # Diff against current matrix, only rows with active soil type and land usage are in scope
        await self.repository.lock_matrix_table()
        existing_rows = await self.repository.select_active_matrix_rows()

        to_delete = []
        to_update = []
        kept_pairs = set()
        for row in existing_rows:
            pair = (row.soil_type_uid, row.land_usage_uid)

            # Pair missing from input, or extra duplicate row of an already kept pair -> delete
            if pair not in incoming or pair in kept_pairs:
                to_delete.append(row.id)
                continue

            kept_pairs.add(pair)
            if row.infiltration_coefficient != incoming[pair]:
                to_update.append({"id": row.id, "infiltration_coefficient": incoming[pair]})

        to_insert = [
            {"soil_type_uid": soil_type_uid, "land_usage_uid": land_usage_uid, "infiltration_coefficient": coefficient}
            for (soil_type_uid, land_usage_uid), coefficient in incoming.items()
            if (soil_type_uid, land_usage_uid) not in kept_pairs
        ]

        await self.repository.delete_matrix_rows(to_delete)
        await self.repository.update_matrix_rows(to_update)
        await self.repository.insert_matrix_rows(to_insert)
        logger.info(f"Infiltration coefficient sync : {len(to_insert)} created, {len(to_update)} updated, {len(to_delete)} deleted")

        return await self.get_all_infiltration_coefficients()
