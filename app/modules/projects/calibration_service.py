from fastapi import HTTPException, status

import uuid
import logging

from app.modules.projects.calibration_repository import CalibrationRepository
from app.modules.projects.schemas.calibration_request import CalibrationCreateRequest, CalibrationFilter
from app.modules.projects.schemas.calibration_response import CalibrationCreateResponse
from app.modules.projects.schemas import CalibrationListResponse
from app.modules.projects.project_repository import ProjectRepository
from app.shared.schemas import PaginationResponse
import math

logger = logging.getLogger(__name__)


class CalibrationService:
    def __init__(self, repository: CalibrationRepository, project_repository: ProjectRepository):
        self.repository = repository
        self.project_repository = project_repository

    async def create_calibration(self, project_uid: uuid.UUID, data: CalibrationCreateRequest) -> CalibrationCreateResponse:
        calibration = await self.repository.create_calibration(project_uid, data)
        return CalibrationCreateResponse.model_validate(calibration)

    async def get_all_calibrations(self, project_uid: uuid.UUID, query_params: CalibrationFilter) -> tuple[list[CalibrationListResponse], PaginationResponse | None]:
        project = await self.project_repository.get_by_uid(project_uid)
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
            
        project_params = project.get("parameters", {})
        
        # Sanitize filters
        allowed_order_by = {"created_at", "name"}
        allowed_order = {"asc", "desc"}
        
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "created_at"
        order = query_params.order if query_params.order.lower() in allowed_order else "desc"
        search = query_params.search.strip() if query_params.search else None
        
        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            "search": search
        }
        
        calibrations = await self.repository.get_calibrations_by_project_uid(project_uid, safe_filters)
        total_results = await self.repository.count_calibrations_by_project_uid(project_uid, safe_filters)
        
        response = []
        for calib in calibrations:
            parameter_changes = {}
            for item in calib.parameter_change:
                key = item.get("key")
                calibrated_value = item.get("value")
                
                proj_key = key
                if proj_key == "initial_groundwater_storage":
                    proj_key = "initialGroundwaterStorage"
                
                previous_value = project_params.get(proj_key, 0)
                parameter_changes[key] = {
                    "previous": previous_value,
                    "calibrated": calibrated_value
                }
                
            response.append(CalibrationListResponse(
                uid = calib.uid,
                name = calib.name,
                parameter_change = parameter_changes
            ))
            
        limit = query_params.limit if query_params.limit > 0 else 10
        total_pages = math.ceil(total_results / limit) if total_results > 0 else 1
        
        meta = PaginationResponse(
            page = query_params.page,
            page_size = limit,
            total_pages = total_pages,
            total_results = total_results
        )
            
        return response, meta