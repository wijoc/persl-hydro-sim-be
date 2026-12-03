"""
Permission catalog. Code checks permissions by these names; the seeder syncs them into the permissions table.

Superadmins (users.is_superadmin) implicitly hold every permission and are not checked against this list.
Global reference data (soil types, land usages, settings) is shared by all organizations, so changing it
needs MASTER_DATA_EDIT, which only a superadmin may grant.
"""
from dataclasses import dataclass


@dataclass(frozen = True)
class PermissionDef:
    name: str
    description: str
    only_superadmin_grant: bool = False


# Permissions
BASIN_READ = "basin.read"
BASIN_CREATE = "basin.create"
BASIN_EDIT = "basin.edit"
BASIN_DELETE = "basin.delete"

DATASET_READ = "dataset.read"
DATASET_CREATE = "dataset.create"
DATASET_EDIT = "dataset.edit"
DATASET_DELETE = "dataset.delete"

PROJECT_READ = "project.read"
PROJECT_CREATE = "project.create"
PROJECT_EDIT = "project.edit"
PROJECT_DELETE = "project.delete"

SIMULATION_RUN = "simulation.run"

REPORT_READ = "report.read"
REPORT_CREATE = "report.create"
REPORT_DELETE = "report.delete"

USER_READ = "user.read"
USER_CREATE = "user.create"
USER_EDIT = "user.edit"
USER_DELETE = "user.delete"

ROLE_READ = "role.read"
ROLE_CREATE = "role.create"
ROLE_EDIT = "role.edit"
ROLE_DELETE = "role.delete"

MASTER_DATA_EDIT = "master_data.edit"

# Initiate permission data
PERMISSIONS: tuple[PermissionDef, ...] = (
    PermissionDef(BASIN_READ, "View basins"),
    PermissionDef(BASIN_CREATE, "Create basins"),
    PermissionDef(BASIN_EDIT, "Edit basins"),
    PermissionDef(BASIN_DELETE, "Delete basins"),
    PermissionDef(DATASET_READ, "View datasets and their time series"),
    PermissionDef(DATASET_CREATE, "Create and duplicate datasets"),
    PermissionDef(DATASET_EDIT, "Edit, validate and normalize datasets and their time series"),
    PermissionDef(DATASET_DELETE, "Delete datasets"),
    PermissionDef(PROJECT_READ, "View projects, calibrations and simulation results"),
    PermissionDef(PROJECT_CREATE, "Create projects and scenarios"),
    PermissionDef(PROJECT_EDIT, "Edit projects"),
    PermissionDef(PROJECT_DELETE, "Delete projects"),
    PermissionDef(SIMULATION_RUN, "Run simulations and create calibrations"),
    PermissionDef(REPORT_READ, "View and download reports"),
    PermissionDef(REPORT_CREATE, "Generate reports"),
    PermissionDef(REPORT_DELETE, "Delete reports"),
    PermissionDef(USER_READ, "View organization members"),
    PermissionDef(USER_CREATE, "Create users in the organization"),
    PermissionDef(USER_EDIT, "Change the role of organization members"),
    PermissionDef(USER_DELETE, "Remove members from the organization"),
    PermissionDef(ROLE_READ, "View roles and permissions"),
    PermissionDef(ROLE_CREATE, "Create custom roles"),
    PermissionDef(ROLE_EDIT, "Edit roles and their permissions"),
    PermissionDef(ROLE_DELETE, "Delete custom roles"),
    PermissionDef(MASTER_DATA_EDIT, "Edit global soil types, land usages and settings shared by all organizations", only_superadmin_grant = True),
)

ALL_PERMISSION_NAMES: frozenset[str] = frozenset(p.name for p in PERMISSIONS)

# Fixed roles created for every organization (roles.is_system = true)
ROLE_ADMIN = "admin"
ROLE_USER = "user"

DEFAULT_ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    ROLE_ADMIN: tuple(p.name for p in PERMISSIONS if not p.only_superadmin_grant),
    ROLE_USER: (BASIN_READ, DATASET_READ, PROJECT_READ, REPORT_READ),
}

DEFAULT_ROLE_DESCRIPTIONS: dict[str, str] = {
    ROLE_ADMIN: "Manages all data, members and roles of the organization",
    ROLE_USER: "Views the organization's data",
}
