"""Writes report sections into the requested file format. CPU bound, called from a worker thread."""
import base64
import csv
import io
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path

from fastapi.encoders import jsonable_encoder
from jinja2 import Environment, FileSystemLoader, select_autoescape
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.modules.reports.report_content import FLOWING_SECTIONS, METHOD_LABELS, SHEET_TITLES, ReportData, ReportSectionContent, ReportTable
from app.modules.reports.schemas.report_request import ReportFormat


@dataclass
class ReportFile:
    content: bytes
    media_type: str
    extension: str


# Media type and file extension of each format, also used when a stored report is downloaded
FILE_TYPES = {
    ReportFormat.PDF: ("application/pdf", "pdf"),
    ReportFormat.CSV: ("application/zip", "zip"),
    ReportFormat.XLSX: ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    ReportFormat.JSON: ("application/json", "json"),
}


def _file(report_format: ReportFormat, content: bytes) -> ReportFile:
    media_type, extension = FILE_TYPES[report_format]
    return ReportFile(content = content, media_type = media_type, extension = extension)


# A4 landscape fits about this many numeric columns; wider tables are split into column chunks
PDF_MAX_COLUMNS = 16

_templates = Environment(
    loader = FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape = select_autoescape(["html"]),
)


def write_report(data: ReportData, sections: list[ReportSectionContent], report_format: ReportFormat) -> ReportFile:
    writers = {
        ReportFormat.JSON: _write_json,
        ReportFormat.CSV: _write_csv,
        ReportFormat.XLSX: _write_xlsx,
        ReportFormat.PDF: _write_pdf,
    }
    return writers[report_format](data, sections)


def _write_json(data: ReportData, sections: list[ReportSectionContent]) -> ReportFile:
    document = {
        "reportName": data.name,
        "generatedAt": data.generated_at.isoformat(),
        "projectUid": str(data.project.uid),
        "projectName": data.project.name,
        "sections": {section.key.value: section.data for section in sections},
    }
    content = json.dumps(jsonable_encoder(document), ensure_ascii = False, indent = 2).encode("utf-8")
    return _file(ReportFormat.JSON, content)


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value):
    # Names are user input: a leading formula character would run as a formula in Excel / Sheets
    return "'" + value if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES) else value


def _write_csv(data: ReportData, sections: list[ReportSectionContent]) -> ReportFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression = zipfile.ZIP_DEFLATED) as archive:
        for index, section in enumerate(sections, start = 1):
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(section.table.titles)
            writer.writerows([_csv_safe(value) for value in row] for row in section.table.rows)
            # BOM so Excel opens it as UTF-8 (units like m³/s, R²)
            archive.writestr(f"{index:02d}_{section.key.value}.csv", "﻿" + text.getvalue())
    return _file(ReportFormat.CSV, buffer.getvalue())


def _write_xlsx(data: ReportData, sections: list[ReportSectionContent]) -> ReportFile:
    workbook = Workbook()
    workbook.remove(workbook.active)
    bold = Font(bold = True)
    for section in sections:
        sheet = workbook.create_sheet(title = SHEET_TITLES.get(section.key, section.title)[:31]) # Excel sheet name limit
        sheet.append(section.table.titles)
        for header in sheet[1]:
            header.font = bold
        for row_index, row in enumerate(section.table.rows, start = 2):
            for column_index, value in enumerate(row, start = 1):
                target = sheet.cell(row = row_index, column = column_index, value = value)
                # openpyxl stores any string starting with "=" as a formula; names are user input, keep them text
                if isinstance(value, str) and value.startswith("="):
                    target.data_type = "s"
        sheet.freeze_panes = "A2"
        for index, title in enumerate(section.table.titles, start = 1):
            sheet.column_dimensions[get_column_letter(index)].width = min(max(len(title) + 2, 12), 40)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return _file(ReportFormat.XLSX, buffer.getvalue())


def _column_chunks(table: ReportTable) -> list[ReportTable]:
    """Split a wide table into tables of at most PDF_MAX_COLUMNS, each repeating the key columns."""
    if len(table.columns) <= PDF_MAX_COLUMNS:
        return [table]
    keys = table.key_columns
    step = PDF_MAX_COLUMNS - keys
    return [
        ReportTable(
            columns = table.columns[:keys] + table.columns[start:start + step],
            rows = [row[:keys] + row[start:start + step] for row in table.rows],
            key_columns = keys,
        )
        for start in range(keys, len(table.columns), step)
    ]


def _number(value, decimals: int | None = None) -> str:
    """pdf cell text: fixed decimals when the column sets them (like the frontend formatNumber), "—" when empty."""
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        if decimals is not None:
            return f"{value:.{decimals}f}"
        return f"{value:,.4f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    return str(value)


def _write_pdf(data: ReportData, sections: list[ReportSectionContent]) -> ReportFile:
    # Imported here: WeasyPrint loads pango on import, only the pdf format needs it
    from weasyprint import HTML
    from weasyprint.urls import URLFetcher

    template = _templates.get_template("report.html")
    html = template.render(
        data = data,
        sections = [
            {
                "section": section,
                "flowing": section.key in FLOWING_SECTIONS,
                "tables": _column_chunks(section.table) if section.table_in_pdf and section.table.rows else [],
                "charts": ["data:image/svg+xml;base64," + base64.b64encode(chart.encode("utf-8")).decode("ascii") for chart in section.charts],
            }
            for section in sections
        ],
        methods = ", ".join(METHOD_LABELS.get(method, method) for method in data.project.methods),
        number = _number,
    )
    # Only data: URLs (charts, map snapshot) are loaded; nothing in the report can make the server fetch a URL
    content = HTML(string = html, url_fetcher = URLFetcher(allowed_protocols = {"data"})).write_pdf()
    return _file(ReportFormat.PDF, content)
