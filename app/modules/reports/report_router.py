import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, status
from app.dependencies.auth import require_permission
from app.core.permissions import REPORT_CREATE, REPORT_DELETE, REPORT_READ
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.core.schemas.api_response import ApiError, ApiNotFound, ApiResponse
from app.dependencies.database import get_db

from app.modules.reports.report_service import ReportService, build_report_service, content_disposition
from app.modules.reports.schemas import ReportCreateRequest, ReportFilter, ReportResponse

router = APIRouter(prefix = "/reports", tags = ["Reports"])


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> ReportService:
    return build_report_service(db)


@router.get(
    "/",
    response_model = ApiResponse[list[ReportResponse]],
    status_code = status.HTTP_200_OK,
    summary = "List a project's reports",
    description = "Reports that can still be downloaded, newest first. Expired reports are removed by the hourly cleanup.",
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Project not found"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Missing or invalid projectId"},
    },
    dependencies = [Depends(require_permission(REPORT_READ))],
)
async def list_reports(
    service: Annotated[ReportService, Depends(_get_service)],
    filters: Annotated[ReportFilter, Depends()],
):
    reports, meta = await service.get_all_reports(filters)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("reports.list_success"),
        data = reports,
        meta = meta,
    )


@router.post(
    "/",
    response_model = ApiResponse[ReportResponse],
    status_code = status.HTTP_201_CREATED,
    summary = "Generate a project report",
    description = (
        "Builds a report of the selected `sections` for one project, stores it for 7 days and returns its record; "
        "download the file with `GET /reports/{uid}/download`. "
        "multipart/form-data, `sections` sent once per value. "
        "`pdf`: charts and tables, `gisMap` uses `mapImage` (a PNG/JPEG file of the Leaflet map snapshot, max 5 MB) and needs it. "
        "`csv`: a zip with one csv per section. `xlsx`: one sheet per section. `json`: one structured object per section. "
        "Sections are always in the fixed report order. `reportName` defaults to `Simulation <completed time>` of the latest completed baseline simulation (the generation time when there is none), in the server timezone. "
        "`dischargeChart`, `dependableFlowChart` and `periodicFlowBreakdownTable` read the latest completed baseline simulation."
    ),
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Project not found, or a simulation section was selected and the project has no completed baseline simulation"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ApiError, "description": "Unknown section or format, no section, or a missing / invalid mapImage"},
    },
    dependencies = [Depends(require_permission(REPORT_CREATE))],
)
async def create_report(
    service: Annotated[ReportService, Depends(_get_service)],
    data: Annotated[ReportCreateRequest, File()], # multipart form: fields + optional map image file
):
    report = await service.create_report(data)
    return ApiResponse(
        status = status.HTTP_201_CREATED,
        success = True,
        message = message("reports.created"),
        data = report,
    )


@router.get(
    "/{uid}/download",
    response_class = FileResponse,
    status_code = status.HTTP_200_OK,
    summary = "Download a stored report",
    responses = {
        status.HTTP_200_OK: {
            "description": "The report file, `Content-Disposition: attachment` with the report name",
            "content": {
                "application/pdf": {},
                "application/zip": {},
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {},
                "application/json": {},
            },
        },
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Report not found or deleted"},
        status.HTTP_410_GONE: {"model": ApiError, "description": "Report expired, generate it again"},
    },
    dependencies = [Depends(require_permission(REPORT_READ))],
)
async def download_report(
    service: Annotated[ReportService, Depends(_get_service)],
    uid: uuid.UUID,
) -> FileResponse:
    path, media_type, file_name = await service.get_report_file(uid)
    return FileResponse(path, media_type = media_type, headers = {"Content-Disposition": content_disposition(file_name)})


@router.delete(
    "/{uid}",
    response_model = ApiResponse[None],
    status_code = status.HTTP_200_OK,
    summary = "Delete a stored report",
    description = "Removes the file and hides the report before it expires.",
    responses = {
        status.HTTP_404_NOT_FOUND: {"model": ApiNotFound, "description": "Report not found or already deleted"},
    },
    dependencies = [Depends(require_permission(REPORT_DELETE))],
)
async def delete_report(
    service: Annotated[ReportService, Depends(_get_service)],
    uid: uuid.UUID,
):
    await service.delete_report(uid)
    return ApiResponse(
        status = status.HTTP_200_OK,
        success = True,
        message = message("reports.deleted"),
        data = None,
    )
