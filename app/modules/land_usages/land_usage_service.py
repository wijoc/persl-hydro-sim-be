from app.core.message_i18n import message
from fastapi import HTTPException, status

import uuid
from datetime import datetime
from decimal import Decimal

from app.models.basin_land_usage import BasinLandUsage
from app.modules.land_usages.land_usage_repository import LandUsageRepository
from app.modules.land_usages.schemas.land_usage_requests import LandUsageFilter, LandUsageCreateRequest, LandUsageUpdateRequest
from app.modules.land_usages.schemas.land_usage_response import LandUsageListResponse, LandUsageResponse, LandUsageOptionResponse
from app.shared.schemas.pagination_response import PaginationResponse

import logging
import math


logger = logging.getLogger(__name__)


class LandUsageService:
    def __init__(self, repository: LandUsageRepository) -> None:
        self.repository = repository

    async def get_all_land_usages(self, query_params: LandUsageFilter) -> tuple[list[LandUsageResponse] | list[LandUsageOptionResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"created_at", "name"}
        allowed_order = {"asc", "desc"}

        # Construct a sanitized dictionary/DTO to decouple router schemas from repository
        # Sanitize 'order_by' and order
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order in allowed_order else "asc"

        # Sanitize 'search'
        search = query_params.search.strip() if query_params.search else None

        safe_filters = {
            "order": order,
            "order_by": order_by,
            "search": search,
        }

        if query_params.limit != -1:
            safe_filters["limit"] = query_params.limit
            safe_filters["offset"] = query_params.offset

        # Sanitize filter view
        allowed_view = {'overview', 'option'}
        view = query_params.view if query_params.view in allowed_view else 'overview'

        if (view == 'overview') :
            land_usages_data = await self.repository.select_land_usages_with_project_count_by_filter(safe_filters)

            land_usages = [LandUsageResponse.model_validate(land_usage) for land_usage in land_usages_data]

            # Pagination calculation
            total_results = await self.repository.count_land_usages_by_filter(safe_filters)
            limit = query_params.limit if query_params.limit > 0 else max(total_results, 1)
            total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
            current_page = query_params.page

            meta = PaginationResponse(
                page = current_page,
                page_size = limit,
                total_pages = total_pages,
                total_results = total_results
            )
            return land_usages, meta
        else :
            # Remove limit and offset if view is option
            safe_filters.pop("limit", None)
            safe_filters.pop("offset", None)

            land_usages_data = await self.repository.select_land_usages_option_by_filter(safe_filters)
            return [LandUsageOptionResponse.model_validate(land_usage) for land_usage in land_usages_data], None

    async def create_land_usage(self, body: LandUsageCreateRequest) -> LandUsageResponse:
        # Sanitize
        name = body.name.strip()

        land_usage = await self.repository.create_land_usage(name)
        return LandUsageResponse.model_validate(land_usage)

    async def update_land_usage(self, uid: uuid.UUID, body: LandUsageUpdateRequest) -> LandUsageResponse:
        land_usage = await self.repository.get_land_usage_by_uid(uid)
        if not land_usage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message('land_usages.not_found'))

        # Sanitize
        name = body.name.strip()

        land_usage = await self.repository.update_land_usage(uid, name)
        return LandUsageResponse.model_validate(land_usage)

    async def delete_land_usage(self, uid: uuid.UUID) -> None:
        land_usage = await self.repository.get_land_usage_by_uid(uid)
        if not land_usage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message('land_usages.not_found'))

        # Check if there are basin still use this data
        basin_count = await self.repository.count_basins_using_land_usage(uid)
        if basin_count > 0:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message('land_usages.in_use'))

        await self.repository.soft_delete_land_usage(uid)
