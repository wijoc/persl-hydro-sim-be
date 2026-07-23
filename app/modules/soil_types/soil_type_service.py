from app.core.message_i18n import message
from fastapi import HTTPException, status

import uuid
from datetime import datetime
from decimal import Decimal

from app.models.basin_soil_type import BasinSoilType
from app.modules.soil_types.soil_type_repository import SoilTypeRepository
from app.modules.soil_types.schemas.soil_type_requests import SoilTypeFilter
from app.modules.soil_types.schemas.soil_type_response import SoilTypeListResponse, SoilTypeResponse, SoilTypeOptionResponse
from app.shared.schemas.pagination_response import PaginationResponse

import logging
import math


logger = logging.getLogger(__name__)


class SoilTypeService:
    def __init__(self, repository: SoilTypeRepository) -> None:
        self.repository = repository

    async def get_all_soil_types(self, query_params: SoilTypeFilter) -> tuple[list[SoilTypeResponse] | list[SoilTypeOptionResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"created_at", "name"}
        allowed_order = {"asc", "desc"}

        # Construct a sanitized dictionary/DTO to decouple router schemas from repository
        # Sanitize 'order_by' and order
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
        }

        # Sanitize filter view
        allowed_view = {'overview', 'option'}
        view = query_params.view if query_params.view in allowed_view else 'overview'

        if (view == 'overview') :
            soil_types_data = await self.repository.select_soil_types_with_project_count_by_filter(safe_filters)
            
            soil_types = [SoilTypeResponse.model_validate(soil_type) for soil_type in soil_types_data]
            
            # Pagination calculation
            total_results = await self.repository.count_soil_types_by_filter(safe_filters)
            limit = query_params.limit if query_params.limit > 0 else 10
            total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
            current_page = query_params.page
            
            meta = PaginationResponse(
                page = current_page,
                page_size = limit,
                total_pages = total_pages,
                total_results = total_results
            )
            return soil_types, meta
        else :
            # Remove limit and offset if view is option
            safe_filters.pop("limit")
            safe_filters.pop("offset")
            
            soil_types_data = await self.repository.select_soil_types_option_by_filter(safe_filters)
            return [SoilTypeOptionResponse.model_validate(soil_type) for soil_type in soil_types_data], None
