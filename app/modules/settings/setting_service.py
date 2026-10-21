from app.core.message_i18n import message
from fastapi import HTTPException, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.models.setting import Setting
from app.modules.settings.setting_repository import SettingRepository
from app.modules.settings.schemas import SettingFilter, SettingBatchUpdateRequest, SettingResponse, SETTING_DEFINITIONS
from app.shared.schemas.pagination_response import PaginationResponse

import logging
import math


logger = logging.getLogger(__name__)


class SettingService:
    def __init__(self, repository: SettingRepository) -> None:
        self.repository = repository

    def _to_response(self, setting: Setting) -> SettingResponse:
        # settings.value is text, convert back to the key type
        response = SettingResponse.model_validate(setting)
        definition = SETTING_DEFINITIONS.get(setting.key)
        if definition:
            response.value = definition.from_storage(setting.value)
            response.default_value = definition.default_value
        return response

    async def get_all_settings(self, query_params: SettingFilter) -> tuple[list[SettingResponse], PaginationResponse]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"created_at", "key", "group"}
        allowed_order = {"asc", "desc"}

        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order in allowed_order else "asc"

        # Sanitize 'search' (trim whitespace and skip if empty string)
        search = query_params.search.strip() if query_params.search else None

        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            "search": search,
            "group": query_params.group.value if query_params.group else None,
        }

        settings_data = await self.repository.select_settings_by_filter(safe_filters)
        settings = [self._to_response(setting) for setting in settings_data]

        # Pagination calculation
        total_results = await self.repository.count_settings_by_filter(safe_filters)
        limit = query_params.limit if query_params.limit > 0 else max(total_results, 1)
        total_pages = math.ceil(total_results / limit) if total_results > 0 else 1

        meta = PaginationResponse(
            page = query_params.page,
            page_size = limit,
            total_pages = total_pages,
            total_results = total_results
        )
        return settings, meta

    async def show_setting(self, key: str) -> SettingResponse:
        setting = await self.repository.get_setting_by_key(key)
        if not setting:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("settings.not_found"))

        return self._to_response(setting)

    async def update_settings(self, body: SettingBatchUpdateRequest) -> list[SettingResponse]:
        # Validate every item first and collect all errors, nothing is saved when 1 item fails
        errors = []
        prepared = []
        seen_keys = set()
        for item in body.settings:
            key = item.key.strip()
            loc = ("body", "settings", key)
            definition = SETTING_DEFINITIONS.get(key)

            if not definition:
                errors.append({"type": "value_error", "loc": loc + ("key",), "msg": "Value error, unknown setting key", "input": key})
                continue
            if key in seen_keys:
                errors.append({"type": "value_error", "loc": loc + ("key",), "msg": "Value error, duplicate setting key", "input": key})
                continue
            seen_keys.add(key)
            if body.group and definition.group != body.group:
                errors.append({"type": "value_error", "loc": loc + ("key",), "msg": f"Value error, setting key does not belong to group {body.group.value}", "input": key})
                continue

            # Same range rule as the basin / project field with the same key
            try:
                value = definition.to_storage(item.value)
            except ValidationError as e:
                errors.extend({**error, "loc": loc + ("value",)} for error in e.errors())
                continue

            prepared.append((key, definition, value, item.description))

        if errors:
            raise RequestValidationError(errors)

        # Upsert : allowed key without row yet is created, existing row is updated
        results = []
        for key, definition, value, description in prepared:
            description = description.strip() if description and description.strip() else None
            setting = await self.repository.upsert_setting(definition.group.value, key, value, description, definition.description)
            results.append(self._to_response(setting))
        return results
