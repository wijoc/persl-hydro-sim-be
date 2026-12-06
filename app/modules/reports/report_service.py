import logging
import math
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.message_i18n import message
from app.models.report import Report
from app.modules.basins.basin_repository import BasinRepository
from app.modules.datasets.dataset_repository import DatasetRepository
from app.modules.datasets.hydrology_service import HydrologyService
from app.modules.projects.project_repository import ProjectRepository
from app.modules.projects.project_service import ProjectService
from app.modules.reports import report_storage
from app.modules.reports.report_content import DISCHARGE_SECTIONS, STRUCTURE_SECTIONS, ReportData, build_sections
from app.modules.reports.report_repository import ReportRepository
from app.modules.reports.report_writers import FILE_TYPES, ReportFile, write_report
from app.modules.reports.schemas import ReportCreateRequest, ReportFilter, ReportFormat, ReportResponse, ReportSection
from app.modules.reports.schemas.report_request import map_image_data_url
from app.modules.simulations.simulation_repository import SimulationRepository
from app.modules.simulations.simulation_service import SimulationService
from app.shared.schemas import PaginationResponse

logger = logging.getLogger(__name__)

# How long a generated report can be downloaded again
REPORT_RETENTION = timedelta(days = 7)
NAME_TIME_FORMAT = "%Y-%m-%d %H:%M:%S %z"


class ReportService:
    def __init__(
        self,
        repository: ReportRepository,
        project_service: ProjectService,
        project_repository: ProjectRepository,
        simulation_service: SimulationService,
        simulation_repository: SimulationRepository,
        basin_repository: BasinRepository,
        dataset_repository: DatasetRepository,
    ):
        self.repository = repository
        self.project_service = project_service
        self.project_repository = project_repository
        self.simulation_service = simulation_service
        self.simulation_repository = simulation_repository
        self.basin_repository = basin_repository
        self.dataset_repository = dataset_repository

    async def create_report(self, request: ReportCreateRequest) -> ReportResponse:
        """Generate the report, store the file and its row; the file is downloadable until expires_at."""
        data = await self._load(request)
        report_file = await run_in_threadpool(self._render, data, request)

        uid = uuid.uuid7()
        file_path = f"{uid}.{report_file.extension}"
        # A report belongs to its project's organization, also for a superadmin in "all organizations" mode
        # (no active organization to stamp it with, see app.core.tenancy)
        organization_uid = await self.project_repository.get_organization_uid(data.project.uid)

        # File first : a row never points to a missing file.
        # A file whose row isn't committed is removed by cleanup_expired_reports
        await run_in_threadpool(report_storage.save, file_path, report_file.content)
        try:
            report = await self.repository.insert(Report(
                uid = uid,
                organization_uid = organization_uid,
                project_uid = data.project.uid,
                simulation_uid = data.discharge.simulation_uid if data.discharge else None,
                name = data.name,
                file_format = request.format.value,
                sections = [section.value for section in request.sections],
                file_size = len(report_file.content),
                file_path = file_path,
                created_at = data.generated_at,
                expires_at = data.generated_at + REPORT_RETENTION,
            ))
        except Exception:
            report_storage.delete(file_path)
            raise
        return ReportResponse.model_validate(report)

    async def get_all_reports(self, filters: ReportFilter) -> tuple[list[ReportResponse], PaginationResponse]:
        # 404 when the project doesn't exist
        await self.project_service.show_project(filters.project_id)

        reports = await self.repository.select_by_project(filters.project_id, filters.limit, filters.offset)
        total_results = await self.repository.count_by_project(filters.project_id)
        page_size = filters.limit if filters.limit > 0 else max(total_results, 1)

        meta = PaginationResponse(
            page = filters.page,
            page_size = page_size,
            total_pages = math.ceil(total_results / page_size) if total_results > 0 else 1,
            total_results = total_results,
        )
        return [ReportResponse.model_validate(report) for report in reports], meta

    async def get_report_file(self, uid: uuid.UUID) -> tuple[Path, str, str]:
        """Stored file of a report: (path, media type, download file name)."""
        report = await self.repository.get_by_uid(uid)
        if not report:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("reports.not_found"))

        path = report_storage.path_of(report.file_path)

        # Expired but not cleaned up yet, or the file is gone: either way it has to be generated again
        if report.expires_at <= datetime.now().astimezone() or not path.is_file():
            raise HTTPException(status_code = status.HTTP_410_GONE, detail = message("reports.expired"))

        media_type, extension = FILE_TYPES[ReportFormat(report.file_format)]
        return path, media_type, f"{report.name}.{extension}"

    async def delete_report(self, uid: uuid.UUID) -> None:
        report = await self.repository.get_for_update(uid)

        if not report:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("reports.not_found"))

        await self.repository.soft_delete([report.uid], datetime.now().astimezone())
        report_storage.delete(report.file_path)

    async def cleanup_expired_reports(self) -> None:
        """Scheduler job: delete expired files and soft delete their rows. The caller commits."""
        now = datetime.now().astimezone()
        reports = await self.repository.select_expired_for_update(now)

        for report in reports:
            report_storage.delete(report.file_path)
        await self.repository.soft_delete([report.uid for report in reports], now)

        # Files without a committed row (request failed after the file was written); a day of margin past the retention
        orphans = await run_in_threadpool(report_storage.delete_older_than, (REPORT_RETENTION + timedelta(days = 1)).total_seconds())

        if reports or orphans:
            logger.info(f"Report cleanup: {len(reports)} expired, {orphans} orphan files removed")

    async def _load(self, request: ReportCreateRequest) -> ReportData:
        """Read only what the selected sections need. Sequential: the services share one database session."""
        sections = set(request.sections)
        generated_at = datetime.now().astimezone()

        # 404 when the project doesn't exist
        project = await self.project_service.show_project(request.project_id)
        data = ReportData(
            name = request.report_name or await self._default_name(project.uid, generated_at),
            generated_at = generated_at,
            project = project,
            map_image = map_image_data_url(request.map_image) if request.map_image else None,
        )

        if sections & STRUCTURE_SECTIONS:
            data.structure = await self.project_service.show_structured_project(project.uid)
        if sections & DISCHARGE_SECTIONS:
            # Latest completed baseline simulation, 404 when the project hasn't been simulated yet
            data.discharge = await self.simulation_service.get_project_discharges(project.uid)
        if ReportSection.GIS_MAP in sections:
            data.basin = await self.basin_repository.get_basin_with_detail_by_uid(project.basin.uid)
        if ReportSection.RAW_TIMESERIES_DATA in sections and project.dataset:
            data.timeseries = await self.dataset_repository.get_timeseries_by_dataset_uid(project.dataset.uid)
        return data

    async def _default_name(self, project_uid: uuid.UUID, generated_at: datetime) -> str:
        """"Simulation <completed time>" of the latest completed baseline simulation (the one the discharge sections use).

        A project that has no completed simulation yet falls back to the generation time.
        """
        baseline = await self.simulation_repository.get_baseline_discharge_context(project_uid)
        completed_at = baseline[0].completed_at if baseline else None
        if completed_at is None:
            return generated_at.strftime(NAME_TIME_FORMAT)

        # Stored in UTC; shown in the server time zone like generated_at
        return f"Simulation {completed_at.astimezone().strftime(NAME_TIME_FORMAT)}"

    @staticmethod
    def _render(data: ReportData, request: ReportCreateRequest) -> ReportFile:
        sections = build_sections(data, request.sections, with_charts = request.format == ReportFormat.PDF)
        return write_report(data, sections, request.format)


def build_report_service(db: AsyncSession) -> ReportService:
    project_repository = ProjectRepository(db)
    dataset_repository = DatasetRepository(db)
    basin_repository = BasinRepository(db)
    simulation_repository = SimulationRepository(db)
    return ReportService(
        repository = ReportRepository(db),
        project_service = ProjectService(repository = project_repository),
        project_repository = project_repository,
        simulation_service = SimulationService(
            project_repository = project_repository,
            dataset_repository = dataset_repository,
            simulation_repository = simulation_repository,
            hydrology_service = HydrologyService(project_repository, dataset_repository, basin_repository),
        ),
        simulation_repository = simulation_repository,
        basin_repository = basin_repository,
        dataset_repository = dataset_repository,
    )


def content_disposition(file_name: str) -> str:
    """attachment header with an ASCII fallback name and the full UTF-8 name (RFC 6266)."""

    # Characters no file system accepts (path separators, ":" from the default time name, control characters)
    safe_name = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "_", file_name).strip() or "report"
    ascii_name = re.sub(r"[^\x20-\x7e]", "_", safe_name)
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe_name, safe = '')}"
