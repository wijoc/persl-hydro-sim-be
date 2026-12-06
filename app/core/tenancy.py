"""
Organization (tenant) isolation, applied once at the ORM session instead of in every repository query.

A request session carries a TenantScope in `session.info` (set by app.dependencies.database.get_db):
- every ORM SELECT / UPDATE / DELETE touching a tenant model gets `organization_uid = <active org>` added,
  including joins, subqueries and correlated EXISTS, so a row of another organization behaves as missing (404);
- every new tenant row is stamped with the active organization on flush, the client never supplies it.

Sessions without a scope (scheduler, task manager jobs, seeders, startup) are system sessions and are not filtered.
Raw `text()` SQL bypasses this and must not be used on tenant tables.
"""
import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import event, false
from sqlalchemy.orm import Session, ORMExecuteState, with_loader_criteria

from app.core.message_i18n import message
from app.models.basin import Basin
from app.models.dataset import Dataset
from app.models.project import Project
from app.models.report import Report

TENANT_MODELS = (Basin, Dataset, Project, Report)

_SCOPE_KEY = "tenant_scope"


@dataclass(frozen = True)
class TenantScope:
    # Active organization, None means no organization selected
    organization_uid: uuid.UUID | None

    # Superadmin without an active organization reads every organization
    all_organizations: bool = False


def set_tenant_scope(session, scope: TenantScope) -> None:
    # AsyncSession.info is the same dict as its sync Session.info
    session.info[_SCOPE_KEY] = scope


def _criteria(scope: TenantScope):
    if scope.organization_uid is None:
        # No active organization and not a superadmin -> nothing is visible
        return [with_loader_criteria(model, false(), include_aliases = True) for model in TENANT_MODELS]
    org_uid = scope.organization_uid
    return [
        with_loader_criteria(model, lambda cls: cls.organization_uid == org_uid, include_aliases = True, track_closure_variables = False)
        for model in TENANT_MODELS
    ]


@event.listens_for(Session, "do_orm_execute")
def _filter_by_organization(state: ORMExecuteState) -> None:
    scope: TenantScope | None = state.session.info.get(_SCOPE_KEY)
    if scope is None or scope.all_organizations:
        return
    if not (state.is_select or state.is_update or state.is_delete):
        return

    # Lazy / column loads re-use the criteria of the statement that loaded the parent
    if state.is_column_load or state.is_relationship_load:
        return

    state.statement = state.statement.options(*_criteria(scope))


@event.listens_for(Session, "before_flush")
def _stamp_organization(session: Session, flush_context, instances) -> None:
    scope: TenantScope | None = session.info.get(_SCOPE_KEY)
    if scope is None:
        # System session: the caller sets organization_uid itself (NOT NULL in the database)
        return
    for obj in session.new:
        if not isinstance(obj, TENANT_MODELS):
            continue
        if scope.organization_uid is None:
            # Superadmin in "all organizations" mode: keep an organization the service derived from a parent row
            # (a report takes its project's). New top level data has no owner to derive: one must be chosen first
            if scope.all_organizations and obj.organization_uid is not None:
                continue
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail = message("auth.organization_required"))
        obj.organization_uid = scope.organization_uid
