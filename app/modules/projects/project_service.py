from app.modules.projects.schemas import ProjectUpdateResponse
from app.modules.projects.schemas import ProjectUpdateRequest
from app.core.message_i18n import message
from fastapi import HTTPException, status

import uuid
from datetime import datetime
from decimal import Decimal

from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.schemas.project_requests import ProjectFilter
from app.modules.projects.schemas.project_responses import ProjectResponse, ProjectListResponse, ProjectOptionResponse, ProjectDetailResponse
from app.modules.projects.schemas.project_create import ProjectCreateRequest, ProjectCreateResponse
from app.modules.projects.schemas.project_update import ProjectUpdateRequest, ProjectUpdateResponse
from app.shared.schemas import PaginationResponse

import logging
import math


logger = logging.getLogger(__name__)

class ProjectService:
    def __init__(self, repository: ProjectRepository):
        self.repository = repository

    async def get_all_projects(self, query_params: ProjectFilter) -> tuple[list[ProjectResponse] | list[ProjectOptionResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns
        allowed_order_by = {"created_at", "name", "basin", "lastRun"}
        allowed_order = {"asc", "desc"}

        # Sanitize and set default 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order.lower() in allowed_order else "desc"

        # Sanitize 'status'
        allowed_status = {"draft", "waiting_dataset", "ready", "running", "completed", "failed", "archived"}
        status = None
        if query_params.status:
            raw_statuses = [s.strip() for s in query_params.status.split(",")]
            status = [s for s in raw_statuses if s in allowed_status]
            if not status:
                status = None

        # Sanitize 'search'
        search = query_params.search.strip() if query_params.search else None

        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            "status": status,
            "search": search
        }

        # Sanitize filter view
        allowed_view = {'overview', 'option'}
        view = query_params.view if query_params.view in allowed_view else 'overview'

        if view == 'overview':
            # Get project row-data
            projects_data = await self.repository.select_projects_with_last_run_by_filter(safe_filters)
            projects = [ProjectResponse.model_validate(project) for project in projects_data]
            
            # Get total rows
            total_results = await self.repository.count_projects_by_filter(safe_filters)

            # Pagination calculation
            limit = query_params.limit if query_params.limit > 0 else 10
            total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
            current_page = query_params.page
            
            meta = PaginationResponse(
                page = current_page,
                page_size = limit,
                total_pages = total_pages,
                total_results = total_results
            )
            return projects, meta
        else:
            # Remove limit and offset if view is option
            safe_filters.pop("limit")
            safe_filters.pop("offset")

            projects_data = await self.repository.select_projects_option_by_filter(safe_filters)
            return [ProjectOptionResponse.model_validate(project) for project in projects_data], None
    
    async def show_project(self, uid: uuid.UUID) -> ProjectDetailResponse:
        project = await self.repository.get_by_uid(uid)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message("projects.not_found")
            )
        return ProjectDetailResponse.model_validate(project)

    async def create_project(self, data: ProjectCreateRequest) -> ProjectCreateResponse:
        # Sanitize free-text string fields (strip leading/trailing whitespace)
        data.name = data.name.strip()
        data.resolution = data.resolution.strip()
        if data.methods:
            data.methods = [m.strip() for m in data.methods]

        project = await self.repository.create_project(data)
        return ProjectCreateResponse.model_validate(project)

    async def update_project(self, uid: uuid.UUID, data: ProjectUpdateRequest) -> ProjectUpdateResponse:
        # Check if project exists
        project_exists = await self.repository.check_project_exists(uid)
        if not project_exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message("projects.not_found")
            )

        # Sanitize free-text string fields (strip leading/trailing whitespace)
        data.name = data.name.strip()
        data.resolution = data.resolution.strip()
        if data.methods:
            data.methods = [m.strip() for m in data.methods]

        project = await self.repository.update_project(uid, data)
        return ProjectUpdateResponse.model_validate(project)