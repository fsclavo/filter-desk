"""HTML renderers for filter and multiplexer build sheets."""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence

from filterdesk.analysis.harmonics import HarmonicReport
from filterdesk.components_std import ESeries, LibraryPart
from filterdesk.domain.circuit import Circuit
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering
from filterdesk.io.build_sheet.html_shell import html_document
from filterdesk.io.build_sheet.markdown import _harmonic_rows
from filterdesk.io.build_sheet.models import _SHEET_HEADERS, BuildSheetRow
from filterdesk.io.build_sheet.rows import (
    _column_value,
    _table_cells,
    multiplexer_build_rows,
    summary_pairs,
)

_REPORT_BOM_COLUMNS: tuple[str, ...] = (
    "ref",
    "type",
    "value",
    "tolerance_pct",
    "v_peak_v",
    "i_peak_a",
    "mpn",
    "package",
)
_REPORT_BOM_HEADERS: dict[str, str] = {
    "ref": "Ref",
    "type": "Type",
    "value": "Value",
    "tolerance_pct": "Tol %",
    "v_peak_v": "Vpk",
    "i_peak_a": "Ipk",
    "mpn": "MPN",
    "package": "Package",
}


def render_build_sheet_html(
    rows: Sequence[BuildSheetRow],
    *,
    spec: FilterSpec | None = None,
    power_w: float = 0.0,
    harmonics: HarmonicReport | None = None,
    title: str = "",
    notes: Sequence[str] = (),
    assumptions: Sequence[str] = (),
) -> str:
    """Render a printable HTML build sheet (no external assets)."""
    body: list[str] = []
    pairs = summary_pairs(spec, power_w=power_w)
    if pairs:
        body += ["<h2>Specification</h2>", "<table>"]
        body += [
            f"<tr><th>{html.escape(key)}</th><td>{html.escape(value)}</td></tr>"
            for key, value in pairs
        ]
        body.append("</table>")

    if harmonics is not None and harmonics.harmonics:
        fundamental = html.escape(format_engineering(harmonics.fundamental_hz, "Hz"))
        body += [
            "<h2>Harmonic rejection</h2>",
            (
                f"<p>Fundamental: {fundamental} "
                f"({harmonics.fundamental_s21_db:.3f} dB)</p>"
            ),
            "<table>",
            "<tr><th>Order</th><th>Frequency</th><th>S21</th><th>Suppression</th></tr>",
        ]
        for order, freq, s21, suppression in _harmonic_rows(harmonics):
            body.append(
                f"<tr><td>{html.escape(order)}</td><td>{html.escape(freq)}</td>"
                f"<td>{html.escape(s21)}</td><td>{html.escape(suppression)}</td></tr>"
            )
        body.append("</table>")
        body.append(
            f"<p>Worst harmonic: order {harmonics.worst_order} "
            f"({harmonics.min_suppression_db:.1f} dB).</p>"
        )

    body += ["<h2>Bill of materials</h2>", "<table>", "<tr>"]
    body += [f"<th>{head}</th>" for head in _SHEET_HEADERS]
    body += ["</tr>"]
    for row in rows:
        body.append("<tr>")
        body += [f"<td>{html.escape(cell)}</td>" for cell in _table_cells(row)]
        body.append("</tr>")
    body.append("</table>")

    if assumptions:
        body.append("<h2>Assumptions</h2>")
        body.append("<ul>")
        body += [f"<li>{html.escape(item)}</li>" for item in assumptions]
        body.append("</ul>")

    if notes:
        body.append("<h2>Notes</h2>")
        body.append("<ul>")
        body += [f"<li>{html.escape(note)}</li>" for note in notes]
        body.append("</ul>")

    return html_document(title or "Filter build sheet", body)


def render_multiplexer_bom_table_html(
    branches: Sequence[tuple[str, Circuit]],
    *,
    columns: Sequence[str] = _REPORT_BOM_COLUMNS,
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> str:
    """Render a compact combined BOM table for the system HTML report."""
    rows = multiplexer_build_rows(
        branches,
        tolerances=tolerances,
        series=series,
        group=group,
        parts=parts,
    )
    html_parts = ["<table>", "<tr>"]
    html_parts.append("<th>Branch</th>")
    html_parts += [f"<th>{html.escape(_REPORT_BOM_HEADERS[c])}</th>" for c in columns]
    html_parts.append("</tr>")
    for label, row in rows:
        html_parts.append("<tr>")
        html_parts.append(f"<td>{html.escape(label)}</td>")
        html_parts += [
            f"<td>{html.escape(_column_value(row, column, human=True))}</td>"
            for column in columns
        ]
        html_parts.append("</tr>")
    html_parts.append("</table>")
    return "\n".join(html_parts)


def render_multiplexer_build_sheet_html(
    branches: Sequence[tuple[str, Circuit]],
    *,
    summary: Sequence[tuple[str, str]] = (),
    title: str = "",
    notes: Sequence[str] = (),
    assumptions: Sequence[str] = (),
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> str:
    """Render a combined printable HTML system build sheet."""
    body: list[str] = []
    if summary:
        body += ["<h2>System</h2>", "<table>"]
        body += [
            f"<tr><th>{html.escape(key)}</th><td>{html.escape(value)}</td></tr>"
            for key, value in summary
        ]
        body.append("</table>")
    rows = multiplexer_build_rows(
        branches,
        tolerances=tolerances,
        series=series,
        group=group,
        parts=parts,
    )
    headers = ("Branch", *_SHEET_HEADERS)
    body += ["<h2>Bill of materials</h2>", "<table>", "<tr>"]
    body += [f"<th>{html.escape(head)}</th>" for head in headers]
    body += ["</tr>"]
    for label, row in rows:
        body.append("<tr>")
        body += [
            f"<td>{html.escape(cell)}</td>" for cell in (label, *_table_cells(row))
        ]
        body.append("</tr>")
    body.append("</table>")
    if assumptions:
        body.append("<h2>Assumptions</h2>")
        body.append("<ul>")
        body += [f"<li>{html.escape(item)}</li>" for item in assumptions]
        body.append("</ul>")
    if notes:
        body.append("<h2>Notes</h2>")
        body.append("<ul>")
        body += [f"<li>{html.escape(note)}</li>" for note in notes]
        body.append("</ul>")
    return html_document(title or "Multiplexer build sheet", body)


__all__ = [
    "render_build_sheet_html",
    "render_multiplexer_bom_table_html",
    "render_multiplexer_build_sheet_html",
]
