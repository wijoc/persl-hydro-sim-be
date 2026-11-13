"""Turns the loaded project data into report sections.

Every section has one table (one csv file / one xlsx sheet / tables in the pdf) and a structured
`data` payload for the json format. Charts, cards and display hints (decimals, cell styles) are only
used by the pdf, which follows the frontend project page (DataTable, SimulationResultSection).
"""
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from statistics import fmean
from typing import Any

from pydantic.alias_generators import to_camel

from app.models.dataset_time_series import DatasetTimeSeries
from app.modules.projects.schemas.project_data import MethodFilter
from app.modules.projects.schemas.project_responses import ProjectDetailResponse, ProjectDetailStructuredResponse, ProjectParameters
from app.modules.reports import report_charts
from app.modules.reports.schemas.report_request import ReportSection
from app.modules.simulations.schemas.simulation_response import DischargeUnitResponse, SimulationDischargeResponse

METHOD_LABELS = {MethodFilter.FJ_MOCK.value: "FJ Mock", MethodFilter.NRECA.value: "NRECA"}

SECTION_TITLES = {
    ReportSection.SUMMARY: "Summary",
    ReportSection.PARAMETER: "Simulation Parameters",
    ReportSection.PROJECT_STRUCTURE: "Project Structure",
    ReportSection.DISCHARGE_CHART: "Discharge Hydrograph",
    ReportSection.DEPENDABLE_FLOW_CHART: "Dependable Flow per Period (Q80) vs Observed Discharge",
    ReportSection.REGRESSION_METRIC: "Regression Metrics",
    ReportSection.PERIODIC_FLOW_BREAKDOWN_TABLE: "Periodic Flow Breakdown",
    ReportSection.GIS_MAP: "GIS Map",
    ReportSection.RAW_TIMESERIES_DATA: "Raw Timeseries Data",
}

# xlsx sheet names are limited to 31 characters
SHEET_TITLES = {ReportSection.DEPENDABLE_FLOW_CHART: "Dependable Flow (Q80)"}

# Short sections printed one after another on the same page; every other section starts on a new page
FLOWING_SECTIONS = {ReportSection.SUMMARY, ReportSection.PARAMETER, ReportSection.PROJECT_STRUCTURE}

# Sections that read the latest completed baseline simulation
DISCHARGE_SECTIONS = {ReportSection.DISCHARGE_CHART, ReportSection.DEPENDABLE_FLOW_CHART, ReportSection.PERIODIC_FLOW_BREAKDOWN_TABLE}

# Sections that read the project tree (scenarios, calibrations, simulations and their metrics)
STRUCTURE_SECTIONS = {ReportSection.SUMMARY, ReportSection.PROJECT_STRUCTURE, ReportSection.REGRESSION_METRIC}

# Decimals of the frontend tables (DISCHARGE_DECIMALS, REGRESSION_METRIC_DECIMALS)
DISCHARGE_DECIMALS = 4
METRIC_DECIMALS = {"nse": 3, "rmse": 4, "pbias": 1, "coefficient_of_determination": 3}

# Periodic flow breakdown columns of each method: (MethodDischargeResponse field, header, decimals)
BREAKDOWN_METHOD_COLUMNS = [
    ("total_run_off", "Run-off (m³/s)", DISCHARGE_DECIMALS),
    ("total_discharge", "Total Discharge (mm/period)", 2),
    ("q80", "Q80 (m³/s)", DISCHARGE_DECIMALS),
]

# Parameter groups of the frontend Simulation Parameters card; FJ Mock extra parameters only when the project runs FJ Mock
FJ_MOCK_PARAMETERS = ("initial_soil_moisture", "initial_groundwater_storage")
PARAMETER_UNITS = {"soil_moisture_capacity": "mm"}

# Every stored timeseries column, for the json report
_TIMESERIES_SKIPPED_COLUMNS = {"id", "uid", "dataset_uid", "validated_at", "created_at", "updated_at", "deleted_at"}
TIMESERIES_COLUMNS = [column.name for column in DatasetTimeSeries.__table__.columns if column.name not in _TIMESERIES_SKIPPED_COLUMNS]

# Raw timeseries table (csv, xlsx, pdf): (DatasetTimeSeries field, header, decimals). Weather values are the period average
TIMESERIES_TABLE_COLUMNS = [
    ("date", "Date", None),
    ("rainfall_in_mm", "Rainfall (mm)", 1),
    ("evapotranspiration_in_mm", "ET (mm)", 1),
    ("observed_discharge_q", "Observed Discharge (m³/s)", DISCHARGE_DECIMALS),
    ("temperature_avg", "Temperature", 2),
    ("humidity_percentage_avg", "Humidity", 2),
    ("wind_speed_avg", "Wind Speed", 2),
    ("pressure_avg", "Pressure", 2),
]

_UNITS = DischargeUnitResponse()


@dataclass
class ReportData:
    name: str
    generated_at: datetime
    project: ProjectDetailResponse
    structure: ProjectDetailStructuredResponse | None = None
    discharge: SimulationDischargeResponse | None = None
    basin: dict | None = None
    timeseries: list[DatasetTimeSeries] | None = None
    map_image: str | None = None


@dataclass
class ReportColumn:
    title: str

    # pdf only: fixed decimals of a number, like the frontend tables.
    # csv / xlsx / json keep the full value
    decimals: int | None = None

    # pdf only,
    # - see report.html: "strong", "accent" (NSE), "tree" (indented by the "level" column),
    # -- "level" (not printed), "type" and "status" (badges)
    style: str | None = None

    # pdf only :
    # - fixed column width (css length);
    # - columns without one share the rest, like the frontend DataTable <col>
    width: str | None = None


@dataclass
class ReportTable:
    columns: list[ReportColumn]
    rows: list[list[Any]]

    # Leading columns repeated on every column chunk when a wide table is split in the pdf
    key_columns: int = 1

    @property
    def titles(self) -> list[str]:
        return [column.title for column in self.columns]

    @property
    def level_index(self) -> int | None:
        return next((index for index, column in enumerate(self.columns) if column.style == "level"), None)


@dataclass
class ReportCard:
    label: str
    value: Any
    unit: str | None = None


@dataclass
class ReportCardGroup:
    title: str | None
    cards: list[ReportCard]


@dataclass
class FlowRange:
    """Lowest / mean / highest of one value per period, like the frontend Flow Summary cards."""
    label: str
    lowest: tuple[float, str] | None = None # (value, period)
    mean: float | None = None
    highest: tuple[float, str] | None = None


@dataclass
class FlowCard:
    title: str
    subtitle: str
    value: float | None
    unit: str
    caption: str
    color: str
    ranges: list[FlowRange]


@dataclass
class ReportSectionContent:
    key: ReportSection
    title: str
    data: Any
    table: ReportTable
    subtitle: str | None = None
    charts: list[str] = field(default_factory = list) # svg, in order
    image: str | None = None # data url
    table_in_pdf: bool = True
    cards: list[ReportCardGroup] = field(default_factory = list)
    flow_cards: list[FlowCard] = field(default_factory = list)
    notes: list[str] = field(default_factory = list)


def cell(value: Any) -> str | int | float | bool | None:
    """Plain value for a table cell (csv, xlsx and pdf)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d") if value.time() == datetime.min.time() else value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(str(cell(item)) for item in value)
    return value


def _label(key: str) -> str:
    """"soil_moisture_capacity" -> "Soil Moisture Capacity", as the frontend labels."""
    return " ".join(word[:1].upper() + word[1:] for word in key.split("_"))


def _method_label(method: str) -> str:
    return METHOD_LABELS.get(method, method)


def _methods_label(methods: list[str]) -> str | None:
    return " & ".join(_method_label(method) for method in methods) or None


def _period(result) -> str:
    # The simulation label ("Jan W1") has no year, a multi year table needs it
    return f"{result.label} {result.date:%Y}"


def _plain_number(value: Decimal | None) -> str | None:
    """0.000665 instead of 6.65E-4, 200 instead of 200.00."""
    return None if value is None else format(value.normalize(), "f")


def _table(columns: list[ReportColumn | str], rows: list[list[Any]], key_columns: int = 1) -> ReportTable:
    return ReportTable(
        columns = [column if isinstance(column, ReportColumn) else ReportColumn(column) for column in columns],
        rows = [[cell(value) for value in row] for row in rows],
        key_columns = key_columns,
    )


def build_sections(data: ReportData, sections: list[ReportSection], with_charts: bool) -> list[ReportSectionContent]:
    builders = {
        ReportSection.SUMMARY: _summary,
        ReportSection.PARAMETER: _parameters,
        ReportSection.PROJECT_STRUCTURE: _structure,
        ReportSection.DISCHARGE_CHART: _discharge,
        ReportSection.DEPENDABLE_FLOW_CHART: _dependable_flow,
        ReportSection.REGRESSION_METRIC: _regression_metrics,
        ReportSection.PERIODIC_FLOW_BREAKDOWN_TABLE: _flow_breakdown,
        ReportSection.GIS_MAP: _gis_map,
        ReportSection.RAW_TIMESERIES_DATA: _raw_timeseries,
    }
    return [builders[section](data, with_charts) for section in sections]


def _walk(node: ProjectDetailStructuredResponse, depth: int = 0):
    yield node, depth
    for child in node.child:
        yield from _walk(child, depth + 1)


def _own_nodes(node: ProjectDetailStructuredResponse):
    """Nodes of the project itself: child scenarios are counted, but not what is inside them (frontend getStructureContent)."""
    for child in node.child:
        yield child
        if child.type != "scenario":
            yield from _own_nodes(child)


def _summary(data: ReportData, with_charts: bool) -> ReportSectionContent:
    project = data.project
    dataset = project.dataset

    own = list(_own_nodes(data.structure))
    nse_values = [values.nse for node in own if node.type == "simulation" for values in node.metrics.values() if values.nse is not None]
    best_nse = max(nse_values) if nse_values else None

    totals = [
        ("Total Simulation", sum(node.type == "simulation" for node in own)),
        ("Total Calibration", sum(node.type == "calibration" for node in own)),
        ("Total Scenario", sum(node.type == "scenario" for node in own)),
        ("Best NSE Score", f"{best_nse:.2f}" if best_nse is not None else None),
        ("Latest Simulation At", project.last_simulation_run),
    ]

    details = [
        ("Type", "Scenario" if project.is_scenario else "Project"),
        ("Parent Project", project.parent_project.name if project.parent_project else None),
        ("Basin", f"{project.basin.name}, {project.basin.country}"),
        ("Methods", _methods_label(project.methods)),
        ("Simulation Resolution", project.resolution.capitalize()),
        ("Dataset", dataset.name if dataset else None),
        ("Dataset Period", f"{dataset.start_date:%Y-%m-%d} to {dataset.end_date:%Y-%m-%d}" if dataset else None),
        ("Dataset Resolution", dataset.input_resolution.capitalize() if dataset and dataset.input_resolution else None),
        ("Status", project.status.capitalize()),
        ("Created At", project.created_at),
    ]

    rows = [
        ["Report name", data.name],
        ["Generated at", data.generated_at.strftime("%Y-%m-%d %H:%M:%S %z")],
        ["Project", project.name],
        *([label, value] for label, value in details + totals),
    ]
    return ReportSectionContent(
        key = ReportSection.SUMMARY,
        title = SECTION_TITLES[ReportSection.SUMMARY],
        data = {
            **project.model_dump(by_alias = True, mode = "json", exclude = {"parameters"}),
            "totals": {to_camel(label.lower().replace(" ", "_")): cell(value) for label, value in totals},
        },
        table = _table(["Field", "Value"], rows),
        table_in_pdf = False,
        cards = [
            ReportCardGroup(None, [ReportCard(label, cell(value)) for label, value in totals]),
            # Parent project only for scenarios
            ReportCardGroup("Project", [ReportCard(label, cell(value)) for label, value in details if value is not None or label != "Parent Project"]),
        ],
    )


def _parameters(data: ReportData, with_charts: bool) -> ReportSectionContent:
    parameters = data.project.parameters
    names = list(ProjectParameters.model_fields)
    catchment = [name for name in names if name not in FJ_MOCK_PARAMETERS]
    groups = [("Catchment Parameters", catchment)]
    if MethodFilter.FJ_MOCK.value in data.project.methods:
        groups.append(("FJ Mock Extra Parameters", list(FJ_MOCK_PARAMETERS)))

    rows = [[_label(name), getattr(parameters, name), PARAMETER_UNITS.get(name)] for name in names]
    return ReportSectionContent(
        key = ReportSection.PARAMETER,
        title = SECTION_TITLES[ReportSection.PARAMETER],
        subtitle = "Hydrological parameters used for this simulation run",
        data = parameters.model_dump(by_alias = True, mode = "json"),
        table = _table(["Parameter", "Value", "Unit"], rows),
        table_in_pdf = False,
        cards = [
            ReportCardGroup(title, [ReportCard(_label(name), _plain_number(getattr(parameters, name)), PARAMETER_UNITS.get(name)) for name in group])
            for title, group in groups
        ],
    )


def _metric_cell(node: ProjectDetailStructuredResponse, key: str) -> Any:
    """One method: the value. Several: one line per method, as the frontend structure table."""
    values = [(method, getattr(metrics, key)) for method, metrics in node.metrics.items()]
    if not values:
        return None
    if len(values) == 1:
        return values[0][1]
    decimals = METRIC_DECIMALS[key]
    return "\n".join(f"{_method_label(method)} {'—' if value is None else f'{value:.{decimals}f}'}" for method, value in values)


def _structure(data: ReportData, with_charts: bool) -> ReportSectionContent:
    rows = [
        [
            depth + 1, node.name, node.type, node.status, _methods_label(node.methods),
            *(_metric_cell(node, key) for key in METRIC_DECIMALS),
            node.date,
        ]
        for node, depth in _walk(data.structure)
    ]
    columns = [
        ReportColumn("Level", style = "level"),
        ReportColumn("Name", style = "tree"),
        ReportColumn("Type", style = "type", width = "22mm"),
        ReportColumn("Status", style = "status", width = "27mm"),
        ReportColumn("Method", width = "28mm"),
        ReportColumn("NSE", METRIC_DECIMALS["nse"], "accent", "16mm"),
        ReportColumn("RMSE", METRIC_DECIMALS["rmse"], width = "16mm"),
        ReportColumn("PBIAS", METRIC_DECIMALS["pbias"], width = "16mm"),
        ReportColumn("R-square", METRIC_DECIMALS["coefficient_of_determination"], width = "16mm"),
        ReportColumn("Date", width = "24mm"),
    ]
    return ReportSectionContent(
        key = ReportSection.PROJECT_STRUCTURE,
        title = SECTION_TITLES[ReportSection.PROJECT_STRUCTURE],
        subtitle = "The project with its simulations, calibrations and scenarios, and the regression metrics of each simulation",
        data = data.structure.model_dump(by_alias = True, mode = "json"),
        table = _table(columns, rows),
    )


def _regression_metrics(data: ReportData, with_charts: bool) -> ReportSectionContent:
    # Every simulation in the tree (baseline, calibrations, scenarios), one row per method
    items = [
        (node, method, values)
        for node, _ in _walk(data.structure) if node.type == "simulation"
        for method, values in node.metrics.items()
    ]
    rows = [
        [node.name, _method_label(method), node.date, values.nse, values.rmse, values.pbias, values.coefficient_of_determination]
        for node, method, values in items
    ]
    section = ReportSectionContent(
        key = ReportSection.REGRESSION_METRIC,
        title = SECTION_TITLES[ReportSection.REGRESSION_METRIC],
        subtitle = "Simulated against observed discharge, for every simulation of the project",
        data = [
            {"simulationUid": str(node.uid), "simulationName": node.name, "method": method, "date": node.date, **values.model_dump(by_alias = True, mode = "json")}
            for node, method, values in items
        ],
        table = _table(
            [
                ReportColumn("Simulation", style = "strong"), ReportColumn("Method", width = "24mm"), ReportColumn("Date", width = "24mm"),
                ReportColumn("NSE", METRIC_DECIMALS["nse"], "accent", "20mm"),
                ReportColumn("RMSE", METRIC_DECIMALS["rmse"], width = "20mm"),
                ReportColumn("PBIAS (%)", METRIC_DECIMALS["pbias"], width = "20mm"),
                ReportColumn("R²", METRIC_DECIMALS["coefficient_of_determination"], width = "20mm"),
            ],
            rows,
        ),
    )
    if not rows:
        section.notes.append("No simulation has regression metrics yet.")
    # A chart only adds something when there is more than one simulation to compare
    if with_charts and len(rows) > 1:
        section.charts = [report_charts.metrics_chart(
            # Multi method simulations are already split into one node per method, named "<simulation> (<method>)"
            labels = [row[0] for row in section.table.rows],
            metrics = [
                (title, [None if row[index] is None else float(row[index]) for row in section.table.rows])
                for title, index in (("NSE", 3), ("RMSE", 4), ("PBIAS (%)", 5), ("R²", 6))
            ],
        )]
    return section


def _discharge(data: ReportData, with_charts: bool) -> ReportSectionContent:
    discharge = data.discharge
    results = discharge.results
    rows = [
        [result.date, _period(result), result.observed_discharge, *(result.methods[m].total_run_off for m in discharge.methods)]
        for result in results
    ]
    section = ReportSectionContent(
        key = ReportSection.DISCHARGE_CHART,
        title = SECTION_TITLES[ReportSection.DISCHARGE_CHART],
        subtitle = f"Observed discharge vs simulated run-off across {discharge.resolution} periods",
        data = {
            "simulationUid": str(discharge.simulation_uid),
            "resolution": discharge.resolution,
            "methods": discharge.methods,
            "unit": _UNITS.total_run_off,
            "results": [
                {
                    "date": cell(result.date),
                    "label": result.label,
                    "observedDischarge": result.observed_discharge,
                    "totalRunOff": {m: result.methods[m].total_run_off for m in discharge.methods},
                }
                for result in results
            ],
        },
        table = _table(
            [
                "Date", "Period",
                ReportColumn("Observed Discharge (m³/s)", DISCHARGE_DECIMALS),
                *(ReportColumn(f"{_method_label(m)} Run-off (m³/s)", DISCHARGE_DECIMALS) for m in discharge.methods),
            ],
            rows,
            key_columns = 2,
        ),
        table_in_pdf = False, # same rows as the periodic flow breakdown, the chart is the point here
    )
    if with_charts:
        section.charts = report_charts.time_series_charts(
            dates = [result.date for result in results],
            series = [("Observed Discharge", None, [result.observed_discharge for result in results])]
                + [(f"{_method_label(m)} Run-off", m, [result.methods[m].total_run_off for result in results]) for m in discharge.methods],
            y_label = "Discharge (m³/s)",
        )
    return section


def _flow_range(label: str, values: list[tuple[float | None, str]], with_mean: bool = True) -> FlowRange:
    points = [(value, period) for value, period in values if value is not None]
    if not points:
        return FlowRange(label)
    return FlowRange(
        label = label,
        lowest = min(points, key = lambda point: point[0]),
        mean = fmean(value for value, _ in points) if with_mean else None,
        highest = max(points, key = lambda point: point[0]),
    )


def _flow_cards(discharge: SimulationDischargeResponse) -> list[FlowCard]:
    """Flow Summary cards of the frontend simulation result: observed, then one card per method."""
    results = discharge.results
    observed = _flow_range("Discharge (m³/s)", [(result.observed_discharge, _period(result)) for result in results])
    cards = [FlowCard(
        title = "Observed",
        subtitle = "Mean discharge · whole simulation",
        value = observed.mean,
        unit = "m³/s",
        caption = "Measured discharge, for comparison with the methods",
        color = report_charts.OBSERVED_COLOR,
        ranges = [observed],
    )]
    for m in discharge.methods:
        fdc = discharge.fdc.get(m)
        cards.append(FlowCard(
            title = _method_label(m),
            subtitle = "Dependable Flow (Q80) · whole simulation",
            value = fdc.q80 if fdc else None,
            unit = "m³/s",
            caption = "Flow available 80% of the time",
            color = report_charts.METHOD_COLORS.get(m, report_charts.FALLBACK_COLORS[0]),
            ranges = [
                _flow_range("Run-off (m³/s)", [(result.methods[m].total_run_off, _period(result)) for result in results]),
                # The mean of per period Q80 is easy to confuse with the whole simulation Q80 above
                _flow_range("Q80 per period", [(result.methods[m].q80, _period(result)) for result in results], with_mean = False),
            ],
        ))
    return cards


def _dependable_flow(data: ReportData, with_charts: bool) -> ReportSectionContent:
    discharge = data.discharge
    results = discharge.results
    rows = [
        [result.date, _period(result), result.observed_discharge, *(result.methods[m].q80 for m in discharge.methods)]
        for result in results
    ]
    section = ReportSectionContent(
        key = ReportSection.DEPENDABLE_FLOW_CHART,
        title = SECTION_TITLES[ReportSection.DEPENDABLE_FLOW_CHART],
        subtitle = "Flow available 80% of the time within each period, against observed discharge",
        data = {
            "simulationUid": str(discharge.simulation_uid),
            "resolution": discharge.resolution,
            "methods": discharge.methods,
            "unit": _UNITS.q80,
            # Q20 / Q50 / Q80 over the whole record, per method
            "fdc": {m: fdc.model_dump(by_alias = True) for m, fdc in discharge.fdc.items()},
            "results": [
                {
                    "date": cell(result.date),
                    "label": result.label,
                    "observedDischarge": result.observed_discharge,
                    "q80": {m: result.methods[m].q80 for m in discharge.methods},
                }
                for result in results
            ],
        },
        table = _table(
            [
                "Date", "Period",
                ReportColumn("Observed Discharge (m³/s)", DISCHARGE_DECIMALS),
                *(ReportColumn(f"{_method_label(m)} Q80 (m³/s)", DISCHARGE_DECIMALS) for m in discharge.methods),
            ],
            rows,
            key_columns = 2,
        ),
        table_in_pdf = False,
        flow_cards = _flow_cards(discharge),
    )
    if all(result.methods[m].q80 is None for result in results for m in discharge.methods):
        section.notes.append("Q80 per period needs at least 3 years of data, see docs/dependable_flow.md.")
    if with_charts:
        section.charts = report_charts.time_series_charts(
            dates = [result.date for result in results],
            series = [("Observed Discharge", None, [result.observed_discharge for result in results])]
                + [(f"{_method_label(m)} Q80", m, [result.methods[m].q80 for result in results]) for m in discharge.methods],
            y_label = "Q80 (m³/s)",
        )
    return section


def _flow_breakdown(data: ReportData, with_charts: bool) -> ReportSectionContent:
    discharge = data.discharge
    # Method name in the header only when two methods share the table
    prefix = (lambda m: f"{_method_label(m)} ") if len(discharge.methods) > 1 else (lambda m: "")
    rows = [
        [
            _period(result), result.rainfall_in_mm, result.evapotranspiration_in_mm, result.observed_discharge,
            *(getattr(result.methods[m], name) for m in discharge.methods for name, _, _ in BREAKDOWN_METHOD_COLUMNS),
        ]
        for result in discharge.results
    ]
    columns = [
        ReportColumn("Period", style = "strong"),
        ReportColumn("Rainfall (mm/period)", 1),
        ReportColumn("ET (mm/period)", 1),
        ReportColumn("Observed (m³/s)", DISCHARGE_DECIMALS),
        *(ReportColumn(prefix(m) + header, decimals) for m in discharge.methods for _, header, decimals in BREAKDOWN_METHOD_COLUMNS),
    ]
    return ReportSectionContent(
        key = ReportSection.PERIODIC_FLOW_BREAKDOWN_TABLE,
        title = SECTION_TITLES[ReportSection.PERIODIC_FLOW_BREAKDOWN_TABLE],
        subtitle = f"Per period rainfall, discharge and dependable flow · {len(rows)} periods",
        # json keeps every result column of every method
        data = discharge.model_dump(by_alias = True, mode = "json", exclude = {"metrics", "parameters"}),
        table = _table(columns, rows),
    )


def _gis_map(data: ReportData, with_charts: bool) -> ReportSectionContent:
    basin = data.basin or {}
    # Stored as [latitude, longitude] strings; GeoJSON wants [longitude, latitude] numbers and a closed ring
    points = [(float(point["latitude"]), float(point["longitude"])) for point in basin.get("polygons") or []]
    ring = [[lon, lat] for lat, lon in points]
    if ring and ring[0] != ring[-1]:
        ring.append(ring[0])
    center = basin.get("center_coordinate") or {}
    center_lat, center_lon = center.get("center_latitude"), center.get("center_longitude")

    section = ReportSectionContent(
        key = ReportSection.GIS_MAP,
        title = SECTION_TITLES[ReportSection.GIS_MAP],
        subtitle = f"Basin {basin.get('name')}" + (f", center {cell(center_lat)}, {cell(center_lon)}" if center_lat is not None and center_lon is not None else ""),
        data = {
            "type": "Feature",
            "properties": {
                "basinUid": str(basin["uid"]) if basin.get("uid") else None,
                "basinName": basin.get("name"),
                "centerLatitude": cell(center_lat),
                "centerLongitude": cell(center_lon),
            },
            "geometry": {"type": "Polygon", "coordinates": [ring]} if len(ring) >= 4 else None,
        },
        table = _table(["Point", "Latitude", "Longitude"], [[index + 1, lat, lon] for index, (lat, lon) in enumerate(points)]),
        image = data.map_image,
        table_in_pdf = False, # the map is the point, coordinates are in csv / xlsx / json
    )
    if not points:
        section.notes.append("The basin has no polygon.")
    return section


def _raw_timeseries(data: ReportData, with_charts: bool) -> ReportSectionContent:
    records = sorted((record for record in data.timeseries or [] if record.deleted_at is None), key = lambda record: record.date)
    # A dataset brings either sunlight fraction or sunshine hours: one column, named after the one it has
    sun_column = ("sunlight_fraction_avg", "Sunlight Fraction", 2) \
        if any(record.sunlight_fraction_avg is not None for record in records) or not any(record.sunshine_hours_avg is not None for record in records) \
        else ("sunshine_hours_avg", "Sunshine", 2)
    table_columns = TIMESERIES_TABLE_COLUMNS + [sun_column]
    dataset = data.project.dataset
    section = ReportSectionContent(
        key = ReportSection.RAW_TIMESERIES_DATA,
        title = SECTION_TITLES[ReportSection.RAW_TIMESERIES_DATA],
        subtitle = f"Dataset {dataset.name} · {len(records)} rows from {cell(records[0].date)} to {cell(records[-1].date)}" if dataset and records else None,
        data = [{to_camel(column): cell(getattr(record, column)) for column in TIMESERIES_COLUMNS} for record in records],
        table = _table(
            [ReportColumn(header, decimals) for _, header, decimals in table_columns],
            [[getattr(record, name) for name, _, _ in table_columns] for record in records],
        ),
    )
    if dataset is None:
        section.notes.append("The project has no dataset.")
    elif not records:
        section.notes.append("The dataset has no timeseries rows.")
    return section
