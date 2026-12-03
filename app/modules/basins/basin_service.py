from app.core.message_i18n import message
from fastapi import HTTPException, status

import uuid
from datetime import datetime
from decimal import Decimal

from app.models.basin import Basin
from app.modules.basins.basin_repository import BasinRepository
from app.modules.basins.schemas.basin_requests import BasinFilter
from app.modules.basins.schemas.basin_responses import (
    BasinDetailResponse,
    BasinResponse,
    BasinOptionResponse,
    BasinOptionMapResponse,
    BasinSummaryResponse,
)
from app.modules.basins.schemas.basin_create import BasinCreateRequest, BasinCreateResponse
from app.modules.basins.schemas.basin_update import BasinUpdateRequest, BasinUpdateResponse
from app.shared.schemas.pagination_response import PaginationResponse

import logging
import math


logger = logging.getLogger(__name__)

class BasinService:
    def __init__(self, repository: BasinRepository) -> None:
        self.repository = repository

    async def get_all_basins(
        self, query_params: BasinFilter
    ) -> tuple[
        list[BasinResponse] | list[BasinOptionMapResponse] | list[BasinOptionResponse],
        PaginationResponse | None
    ]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"created_at", "name", "river_name", "status"}
        allowed_order = {"asc", "desc"}

        # Construct a sanitized dictionary/DTO to decouple router schemas from repository
        # Sanitize 'order_by' and order
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order in allowed_order else "asc"

        # Sanitize 'status'
        allowed_statuses = {"draft", "active", "inactive"}
        status = None
        if query_params.status:
            raw_statuses = [s.strip() for s in query_params.status.split(",")]
            status = [s for s in raw_statuses if s in allowed_statuses]
            if not status:
                status = None

        # Sanitize 'search' (trim whitespace and skip if empty string)
        search = query_params.search.strip() if query_params.search else None

        safe_filters = {
            "order": order,
            "order_by": order_by,
            "status": status,
            "search": search,
        }

        if query_params.limit != -1:
            safe_filters["limit"] = query_params.limit
            safe_filters["offset"] = query_params.offset

        # Sanitize filter view
        allowed_view = {'overview', 'option', 'optionmap'}
        raw_view = (query_params.view or 'overview').strip().lower()
        view = raw_view if raw_view in allowed_view else 'overview'

        if (view == 'overview') :
            basins_data = await self.repository.select_basins_with_project_count_by_filter(safe_filters)

            # --- Data Transformation & Validation ---
            # 1. `[ ... for basin in basins_data ]` is a Python "list comprehension".
            #    It's a concise way to loop over every dictionary in the `basins_data` list
            #    and create a brand new list from the results.
            #
            # 2. `BasinResponse` is a Pydantic model. Pydantic is used by FastAPI for data validation.
            #
            # 3. `model_validate(basin)` is a Pydantic v2 function.
            #    It takes the raw Python dictionary (`basin`) returned by our repository,
            #    checks if it has all the required fields (like uid, name, project_count) with the right types,
            #    and converts it into a structured `BasinResponse` object (also known as a DTO - Data Transfer Object).
            #
            # 4. Why do we do this here?
            #    Returning fully validated Pydantic objects from the service ensures the Router
            #    gets exactly what it expects. It prevents FastAPI from throwing internal
            #    "Serialization Errors" when it tries to convert raw database models into JSON for the API response.
            basins = [BasinResponse.model_validate(basin) for basin in basins_data]

            # Pagination calculation
            total_results = await self.repository.count_basins_by_filter(safe_filters)
            limit = query_params.limit if query_params.limit > 0 else max(total_results, 1)
            total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
            current_page = query_params.page

            meta = PaginationResponse(
                page = current_page,
                page_size = limit,
                total_pages = total_pages,
                total_results = total_results
            )
            return basins, meta
        else :
            # Remove limit and offset if view is option or optionmap
            safe_filters.pop("limit", None)
            safe_filters.pop("offset", None)

            basins_data = await self.repository.select_basins_option_by_filter(safe_filters)
            if view == "optionmap":
                return [BasinOptionMapResponse.model_validate(basin) for basin in basins_data], None
            return [BasinOptionResponse.model_validate(basin) for basin in basins_data], None

    async def show_basin(self, uid: uuid.UUID) -> BasinDetailResponse:
        basin = await self.repository.get_basin_with_detail_by_uid(uid)

        if not basin:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message('basins.not_found'))

        return BasinDetailResponse.model_validate(basin)

    async def create_basin(self, body: BasinCreateRequest) -> BasinCreateResponse:
        # Sanitize free-text string fields (strip leading/trailing whitespace)
        body.name = body.name.strip()
        if body.description:
            body.description = body.description.strip()
        body.country = body.country.strip()
        body.region = body.region.strip()
        body.river_name = body.river_name.strip()

        basin = await self.repository.create_basin(body)
        return BasinCreateResponse.model_validate(basin)

    async def update_basin(self, uid: uuid.UUID, body: BasinUpdateRequest) -> BasinUpdateResponse:
        basin = await self.repository.get_basin_with_detail_by_uid(uid)

        if not basin:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message('basins.not_found'))

        # Sanitize free-text string fields (strip leading/trailing whitespace)
        body.name = body.name.strip()
        if body.description:
            body.description = body.description.strip()
        body.country = body.country.strip()
        body.region = body.region.strip()
        body.river_name = body.river_name.strip()

        basin = await self.repository.update_basin(uid, body)
        return BasinUpdateResponse.model_validate(basin)

    async def delete_basin(self, uid: uuid.UUID) -> None:
        basin = await self.repository.get_by_uid(uid)
        if not basin:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message('basins.not_found'))

        await self.repository.soft_delete_basin(uid)

    async def get_basin_summary(self) -> BasinSummaryResponse:
        summary = await self.repository.get_basin_summary()
        return BasinSummaryResponse.model_validate(summary)
