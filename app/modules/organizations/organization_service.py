import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy import exists, select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.message_i18n import message
from app.models.basin import Basin
from app.models.dataset import Dataset
from app.models.project import Project
from app.models.organization import Organization
from app.modules.organizations.organization_repository import OrganizationRepository
from app.modules.organizations.schemas import OrganizationFilter, OrganizationRequest, OrganizationResponse
from app.modules.roles.role_repository import RoleRepository
from app.shared.schemas import PaginationResponse


class OrganizationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = OrganizationRepository(db)
        self.roles = RoleRepository(db)

    async def list_organizations(self, query_params: OrganizationFilter) -> tuple[list[OrganizationResponse], PaginationResponse | None]:
        # Whitelist of allowed sortable columns to prevent unauthorized sorting / AttributeError
        allowed_order_by = {"name", "created_at"}
        allowed_order = {"asc", "desc"}

        # Sanitize 'order_by' and 'order'
        order_by = query_params.order_by if query_params.order_by in allowed_order_by else "name"
        order = query_params.order.lower() if query_params.order.lower() in allowed_order else "asc"

        # Construct a sanitized dictionary to decouple router schemas from repository
        safe_filters = {
            "limit": query_params.limit,
            "offset": query_params.offset,
            "order": order,
            "order_by": order_by,
            # Sanitize 'search' (trim whitespace and skip if empty string)
            "search": query_params.search.strip() or None if query_params.search else None,
        }

        # Sanitize filter view
        allowed_view = {"overview", "option"}
        raw_view = (query_params.view or "overview").strip().lower()
        view = raw_view if raw_view in allowed_view else "overview"

        if view == "option":
            # Every organization (no paging), for dropdowns
            safe_filters["limit"] = -1
            organizations = await self.repository.select_by_filter(safe_filters)
            return [OrganizationResponse.model_validate(o) for o in organizations], None

        organizations = await self.repository.select_by_filter(safe_filters)
        total = await self.repository.count_by_filter(safe_filters)
        page_size = query_params.limit if query_params.limit > 0 else max(total, 1)
        meta = PaginationResponse(page = query_params.page, page_size = page_size, total_pages = max(math.ceil(total / page_size), 1), total_results = total)
        return [OrganizationResponse.model_validate(o) for o in organizations], meta

    async def show_organization(self, uid: uuid.UUID) -> OrganizationResponse:
        return OrganizationResponse.model_validate(await self._get(uid))

    async def create_organization(self, data: OrganizationRequest) -> OrganizationResponse:
        name = await self._unique_name(data.name)
        organization = await self.repository.create(name)
        await self.roles.create_default_roles(organization.uid)
        return OrganizationResponse.model_validate(organization)

    async def update_organization(self, uid: uuid.UUID, data: OrganizationRequest) -> OrganizationResponse:
        organization = await self._get(uid)
        name = await self._unique_name(data.name, exclude_uid = uid)
        return OrganizationResponse.model_validate(await self.repository.update_name(organization, name))

    async def delete_organization(self, uid: uuid.UUID) -> None:
        await self._get(uid)
        # Refuse while it still owns data, so deleting an organization never hides basins / datasets / projects
        owns_data = (await self.db.execute(select(or_(
            exists().where(Basin.organization_uid == uid, Basin.deleted_at.is_(None)),
            exists().where(Dataset.organization_uid == uid, Dataset.deleted_at.is_(None)),
            exists().where(Project.organization_uid == uid, Project.deleted_at.is_(None)),
        )))).scalar()
        if owns_data:
            raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail = message("organizations.has_data"))
        # Members lose access on their next request (membership check in the auth dependency)
        await self.repository.soft_delete(uid)

    async def _get(self, uid: uuid.UUID) -> Organization:
        organization = await self.repository.get_by_uid(uid)
        if not organization:
            raise HTTPException(status_code = status.HTTP_404_NOT_FOUND, detail = message("organizations.not_found"))
        return organization

    async def _unique_name(self, name: str, exclude_uid: uuid.UUID | None = None) -> str:
        name = name.strip()
        if await self.repository.name_exists(name, exclude_uid):
            raise HTTPException(
                status_code = status.HTTP_409_CONFLICT,
                detail = {"message": message("organizations.name_taken"), "errors": {"name": [message("organizations.name_taken")]}},
            )
        return name
