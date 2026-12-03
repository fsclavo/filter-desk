"""BOM / build-sheet export (Phase 12 #7).

Writes one row per physical part (compound elements expanded) as CSV, or a
human-readable build sheet as Markdown / HTML with the specification summary.

Rows can optionally be snapped to an E-series (nearest preferred value and the
relative change) and grouped by part (combined refs + quantity). Winding columns
are populated when a component carries winding metadata.
"""

from __future__ import annotations

import csv
import html
import io
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from filterdesk.analysis.harmonics import HarmonicReport
from filterdesk.analysis.practicality import assess_practicality
from filterdesk.analysis.stress import StressReport
from filterdesk.components_std import ESeries, LibraryPart, nearest_e_series
from filterdesk.confidence import assumptions_for_circuit
from filterdesk.domain.circuit import (
    Circuit,
    PhysicalComponent,
    physical_components,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering
from filterdesk.services.build_guides import build_guide_note


class BuildSheetError(ValueError):
    """Raised for an unsupported output format or column."""


@dataclass(frozen=True, slots=True)
class BuildSheetRow:
    """One BOM line with optional tolerance, stress and realization details."""

    ref: str
    role: str
    kind: str
    value: float
    unit: str
    value_text: str
    qty: int = 1
    tolerance_pct: float | None = None
    parasitic: str = ""
    v_peak_v: float | None = None
    i_peak_a: float | None = None
    series: str | None = None
    nearest_value: float | None = None
    delta_pct: float | None = None
    dcr_ohm: float | None = None
    srf_hz: float | None = None
    core: str = ""
    turns: int | None = None
    wire_awg: int | None = None
    winding_option: str = ""
    substrate: str = ""
    width_mm: float = 0.0
    length_mm: float = 0.0
    angle_deg: float = 0.0
    stub_kind: str = ""
    manufacturer: str = ""
    mpn: str = ""
    package: str = ""
    part_id: str = ""


BOM_COLUMNS: tuple[str, ...] = (
    "ref",
    "qty",
    "role",
    "type",
    "value",
    "value_si",
    "unit",
    "series",
    "nearest_value",
    "delta_pct",
    "tolerance_pct",
    "parasitic",
    "dcr_ohm",
    "srf_hz",
    "core",
    "turns",
    "wire_awg",
    "winding_option",
    "substrate",
    "width_mm",
    "length_mm",
    "angle_deg",
    "stub_kind",
    "v_peak_v",
    "i_peak_a",
)

#: Columns shown in the human-readable Markdown/HTML tables (kept compact).
_SHEET_COLUMNS: tuple[str, ...] = (
    "ref",
    "role",
    "type",
    "value",
    "tolerance_pct",
    "parasitic",
    "v_peak_v",
    "i_peak_a",
    "series",
    "nearest_value",
    "delta_pct",
    "dcr_ohm",
    "srf_hz",
    "core",
    "turns",
    "wire_awg",
    "winding_option",
    "substrate",
    "width_mm",
    "length_mm",
    "angle_deg",
    "stub_kind",
    "manufacturer",
    "mpn",
    "package",
)
_SHEET_HEADERS: tuple[str, ...] = (
    "Ref",
    "Role",
    "Type",
    "Value",
    "Tol",
    "Parasitic",
    "Vpk",
    "Ipk",
    "Series",
    "Nearest",
    "d%",
    "DCR",
    "SRF",
    "Core",
    "Turns",
    "AWG",
    "Option",
    "Substrate",
    "W",
    "L",
    "Angle",
    "Stub",
    "Mfr",
    "MPN",
    "Package",
)


def _balun_value_text(comp: PhysicalComponent) -> str:
    winding = comp.winding
    if winding is None or winding.turns is None:
        return f"{comp.value:.4g}:1"
    secondary = winding.turns_secondary
    if secondary is None:
        return f"{winding.turns}T"
    if secondary >= winding.turns:
        turns = f"1:{secondary / winding.turns:.3g}"
    else:
        turns = f"{winding.turns / secondary:.3g}:1"
    impedance = (
        f"{winding.impedance_ratio:.4g}" if winding.impedance_ratio is not None else "?"
    )
    return f"{turns} turns / {impedance} Z"


def _balun_parasitic_text(comp: PhysicalComponent) -> str:
    assert comp.winding is not None
    text = f"balun {comp.winding.material} {comp.winding.topology}"
    if comp.winding_option:
        text += f"; option {comp.winding_option}"
    if comp.dcr_primary_ohm is not None or comp.dcr_secondary_ohm is not None:
        low = "?" if comp.dcr_primary_ohm is None else f"{comp.dcr_primary_ohm:.3g}"
        high = (
            "?" if comp.dcr_secondary_ohm is None else f"{comp.dcr_secondary_ohm:.3g}"
        )
        text += f"; DCR low/high {low}/{high} Ohm"
    if comp.leakage_h:
        text += f"; Lk {format_engineering(comp.leakage_h, 'H', digits=3)}"
    return text


def _parasitic_text(comp: PhysicalComponent) -> str:
    parts: list[str] = []
    if comp.series_resistance_ohm:
        parts.append(f"R={format_engineering(comp.series_resistance_ohm, 'Ohm')}")
    if comp.parallel_capacitance_f:
        parts.append(f"Cp={format_engineering(comp.parallel_capacitance_f, 'F')}")
    if comp.esr_ohm:
        parts.append(f"ESR={format_engineering(comp.esr_ohm, 'Ohm')}")
    if comp.esl_h:
        parts.append(f"ESL={format_engineering(comp.esl_h, 'H')}")
    return "  ".join(parts)


def _component_srf_hz(comp: PhysicalComponent) -> float | None:
    if comp.kind == "inductor" and comp.parallel_capacitance_f > 0.0:
        return 1.0 / (
            2.0 * math.pi * math.sqrt(comp.value * comp.parallel_capacitance_f)
        )
    if comp.kind == "capacitor" and comp.esl_h > 0.0:
        return 1.0 / (2.0 * math.pi * math.sqrt(comp.esl_h * comp.value))
    return None


def _nearest(value: float, series: ESeries) -> tuple[float, float]:
    snapped = nearest_e_series(value, series)
    delta_pct = 100.0 * (snapped - value) / value
    return snapped, delta_pct


def _group_key(row: BuildSheetRow) -> tuple[object, ...]:
    if row.series is not None and row.nearest_value is not None:
        part = (row.kind, row.series, round(row.nearest_value, 15))
    else:
        part = (row.kind, row.value_text, round(row.value, 15))
    return (
        part,
        row.tolerance_pct,
        row.core,
        row.turns,
        row.wire_awg,
        row.winding_option,
        row.substrate,
        row.width_mm,
        row.length_mm,
        row.angle_deg,
        row.stub_kind,
        row.manufacturer,
        row.mpn,
        row.package,
        row.part_id,
    )


def _max_optional(a: float | None, b: float | None) -> float | None:
    values = [value for value in (a, b) if value is not None]
    return max(values) if values else None


def _group_rows(rows: list[BuildSheetRow]) -> list[BuildSheetRow]:
    grouped: dict[tuple[object, ...], BuildSheetRow] = {}
    order: list[tuple[object, ...]] = []
    for row in rows:
        key = _group_key(row)
        if key not in grouped:
            grouped[key] = row
            order.append(key)
            continue
        existing = grouped[key]
        grouped[key] = replace(
            existing,
            ref=f"{existing.ref}, {row.ref}",
            qty=existing.qty + row.qty,
            v_peak_v=_max_optional(existing.v_peak_v, row.v_peak_v),
            i_peak_a=_max_optional(existing.i_peak_a, row.i_peak_a),
        )
    return [grouped[key] for key in order]


def build_sheet_rows(
    circuit: Circuit,
    *,
    tolerances: Mapping[str, float] | None = None,
    stress: StressReport | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> list[BuildSheetRow]:
    """Expand ``circuit`` into BOM rows (optionally snapped and grouped)."""
    tol = tolerances or {}
    part_map = parts or {}
    by_ref = {e.ref: e for e in stress.entries} if stress is not None else {}
    rows: list[BuildSheetRow] = []
    for comp in physical_components(circuit):
        library_part = part_map.get(comp.ref)
        entry = by_ref.get(comp.ref)
        series_tag: str | None = None
        nearest: float | None = None
        delta: float | None = None
        if (
            series is not None
            and comp.kind in {"inductor", "capacitor"}
            and comp.value > 0.0
        ):
            series_tag = series.value
            nearest, delta = _nearest(comp.value, series)
        rows.append(
            BuildSheetRow(
                ref=comp.ref,
                role=comp.role,
                kind=comp.kind,
                value=comp.value,
                unit=comp.unit,
                value_text=(
                    (
                        _balun_value_text(comp)
                        if comp.kind == "balun"
                        else f"{comp.value:.4g}:1"
                    )
                    if comp.kind in {"transformer", "balun"}
                    else format_engineering(comp.value, comp.unit, digits=6)
                ),
                tolerance_pct=tol.get(comp.ref),
                parasitic=(
                    "ideal"
                    if comp.kind == "transformer"
                    else (
                        _balun_parasitic_text(comp)
                        if comp.kind == "balun" and comp.winding is not None
                        else (
                            "TEM line"
                            if comp.kind == "microstrip_line"
                            else (
                                f"TEM {comp.stub_kind} stub"
                                if comp.kind == "microstrip_stub"
                                else _parasitic_text(comp)
                            )
                        )
                    )
                ),
                v_peak_v=entry.v_peak_v if entry is not None else None,
                i_peak_a=entry.i_peak_a if entry is not None else None,
                series=series_tag,
                nearest_value=nearest,
                delta_pct=delta,
                dcr_ohm=(
                    comp.series_resistance_ohm
                    if comp.kind == "inductor" and comp.series_resistance_ohm > 0.0
                    else (
                        (comp.dcr_primary_ohm or 0.0) + (comp.dcr_secondary_ohm or 0.0)
                        if comp.kind == "balun"
                        and (
                            comp.dcr_primary_ohm is not None
                            or comp.dcr_secondary_ohm is not None
                        )
                        else None
                    )
                ),
                srf_hz=(
                    comp.srf_hz if comp.srf_hz is not None else _component_srf_hz(comp)
                ),
                core=comp.winding.core if comp.winding is not None else "",
                turns=comp.winding.turns if comp.winding is not None else None,
                wire_awg=(comp.winding.wire_awg if comp.winding is not None else None),
                winding_option=comp.winding_option,
                substrate=comp.substrate,
                width_mm=comp.width_mm,
                length_mm=comp.length_mm,
                angle_deg=comp.angle_deg,
                stub_kind=comp.stub_kind,
                manufacturer=(
                    library_part.manufacturer if library_part is not None else ""
                ),
                mpn=library_part.mpn if library_part is not None else "",
                package=library_part.package if library_part is not None else "",
                part_id=library_part.id if library_part is not None else "",
            )
        )
    return _group_rows(rows) if group else rows


def _column_value(row: BuildSheetRow, column: str, *, human: bool = False) -> str:
    if column == "ref":
        return row.ref
    if column == "qty":
        return str(row.qty)
    if column == "role":
        return row.role
    if column == "type":
        return row.kind
    if column == "value":
        return row.value_text
    if column == "value_si":
        return f"{row.value:.6g}"
    if column == "unit":
        return row.unit
    if column == "series":
        return row.series or ""
    if column == "nearest_value":
        if row.nearest_value is None:
            return ""
        return (
            format_engineering(row.nearest_value, row.unit, digits=6)
            if human
            else f"{row.nearest_value:.6g}"
        )
    if column == "delta_pct":
        return "" if row.delta_pct is None else f"{row.delta_pct:+.2f}"
    if column == "tolerance_pct":
        return "" if row.tolerance_pct is None else f"{row.tolerance_pct:g}"
    if column == "parasitic":
        return row.parasitic
    if column == "dcr_ohm":
        return "" if row.dcr_ohm is None else f"{row.dcr_ohm:.4g}"
    if column == "srf_hz":
        if row.srf_hz is None:
            return ""
        return (
            format_engineering(row.srf_hz, "Hz", digits=6)
            if human
            else f"{row.srf_hz:.6g}"
        )
    if column == "core":
        return row.core
    if column == "turns":
        return "" if row.turns is None else str(row.turns)
    if column == "wire_awg":
        return "" if row.wire_awg is None else str(row.wire_awg)
    if column == "winding_option":
        return row.winding_option
    if column == "substrate":
        return row.substrate
    if column == "width_mm":
        return "" if row.width_mm <= 0.0 else f"{row.width_mm:.4g}"
    if column == "length_mm":
        return "" if row.length_mm <= 0.0 else f"{row.length_mm:.4g}"
    if column == "angle_deg":
        return "" if row.angle_deg <= 0.0 else f"{row.angle_deg:.4g}"
    if column == "stub_kind":
        return row.stub_kind
    if column == "manufacturer":
        return row.manufacturer
    if column == "mpn":
        return row.mpn
    if column == "package":
        return row.package
    if column == "part_id":
        return row.part_id
    if column == "v_peak_v":
        return "" if row.v_peak_v is None else f"{row.v_peak_v:.4g}"
    if column == "i_peak_a":
        return "" if row.i_peak_a is None else f"{row.i_peak_a:.4g}"
    raise BuildSheetError(f"unknown column: {column!r}")


def summary_pairs(
    spec: FilterSpec | None,
    *,
    power_w: float = 0.0,
) -> list[tuple[str, str]]:
    """Specification rows for the build-sheet header (empty without a spec)."""
    if spec is None:
        return []
    pairs: list[tuple[str, str]] = [
        ("Family", spec.family.value),
        ("Response", spec.response.value),
        ("Order", str(spec.order)),
    ]
    if spec.cutoff_hz > 0.0:
        pairs.append(("Cutoff", format_engineering(spec.cutoff_hz, "Hz", digits=6)))
    if spec.f_center_hz is not None:
        pairs.append(("Center", format_engineering(spec.f_center_hz, "Hz", digits=6)))
    if spec.bandwidth_hz is not None:
        pairs.append(
            ("Bandwidth", format_engineering(spec.bandwidth_hz, "Hz", digits=6))
        )
    pairs.append(("Source Z", format_engineering(spec.z_source_ohm, "Ohm")))
    pairs.append(("Load Z", format_engineering(spec.z_load_ohm, "Ohm")))
    if spec.passband_ripple_db is not None:
        pairs.append(("Passband ripple", f"{spec.passband_ripple_db:g} dB"))
    if spec.stopband_attenuation_db is not None:
        pairs.append(("Stopband attenuation", f"{spec.stopband_attenuation_db:g} dB"))
    if spec.m_parameter is not None:
        pairs.append(("m parameter", f"{spec.m_parameter:g}"))
    if power_w > 0.0:
        pairs.append(("Forward power", f"{power_w:g} W"))
    return pairs


def render_bom_csv(
    rows: Sequence[BuildSheetRow],
    *,
    columns: Sequence[str] | None = None,
) -> str:
    """Render a machine-readable BOM table (one row per physical part)."""
    selected = tuple(columns) if columns is not None else BOM_COLUMNS
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(selected)
    for row in rows:
        writer.writerow([_column_value(row, column) for column in selected])
    return buf.getvalue()


def _table_cells(row: BuildSheetRow) -> list[str]:
    return [_column_value(row, column, human=True) for column in _SHEET_COLUMNS]


def _harmonic_rows(report: HarmonicReport) -> list[tuple[str, str, str, str]]:
    return [
        (
            str(h.order),
            format_engineering(h.frequency_hz, "Hz", digits=6),
            f"{h.s21_db:.3f} dB",
            f"{h.suppression_db:.1f} dB",
        )
        for h in report.harmonics
    ]


def render_build_sheet_markdown(
    rows: Sequence[BuildSheetRow],
    *,
    spec: FilterSpec | None = None,
    power_w: float = 0.0,
    harmonics: HarmonicReport | None = None,
    title: str = "",
    notes: Sequence[str] = (),
    assumptions: Sequence[str] = (),
) -> str:
    """Render a Markdown build sheet (spec summary + BOM + notes)."""
    lines: list[str] = [f"# {title.strip() or 'Filter build sheet'}"]

    pairs = summary_pairs(spec, power_w=power_w)
    if pairs:
        lines += ["", "## Specification", "", "| Item | Value |", "| --- | --- |"]
        lines += [f"| {key} | {value} |" for key, value in pairs]

    if harmonics is not None and harmonics.harmonics:
        lines += [
            "",
            "## Harmonic rejection",
            "",
            f"Fundamental: {format_engineering(harmonics.fundamental_hz, 'Hz')} "
            f"({harmonics.fundamental_s21_db:.3f} dB)",
            "",
            "| Order | Frequency | S21 | Suppression |",
            "| --- | --- | --- | --- |",
        ]
        lines += [
            f"| {order} | {freq} | {s21} | {suppression} |"
            for order, freq, s21, suppression in _harmonic_rows(harmonics)
        ]
        lines += [
            "",
            f"Worst harmonic: order {harmonics.worst_order} "
            f"({harmonics.min_suppression_db:.1f} dB).",
        ]

    lines += [
        "",
        "## Bill of materials",
        "",
        "| " + " | ".join(_SHEET_HEADERS) + " |",
        "| " + " | ".join("---" for _ in _SHEET_HEADERS) + " |",
    ]
    lines += ["| " + " | ".join(_table_cells(row)) + " |" for row in rows]

    if assumptions:
        lines += ["", "## Assumptions", ""]
        lines += [f"- {item}" for item in assumptions]

    if notes:
        lines += ["", "## Notes", ""]
        lines += [f"- {note}" for note in notes]

    lines.append("")
    return "\n".join(lines)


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
    heading = html.escape(title.strip() or "Filter build sheet")
    parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{heading}</title>",
        "<style>",
        "body{font-family:sans-serif;margin:2rem;color:#111}",
        "table{border-collapse:collapse;margin-top:.5rem}",
        "th,td{border:1px solid #999;padding:.3rem .5rem;text-align:left}",
        "th{background:#eee}",
        "h1{margin-bottom:.2rem}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{heading}</h1>",
    ]

    pairs = summary_pairs(spec, power_w=power_w)
    if pairs:
        parts += ["<h2>Specification</h2>", "<table>"]
        parts += [
            f"<tr><th>{html.escape(key)}</th><td>{html.escape(value)}</td></tr>"
            for key, value in pairs
        ]
        parts.append("</table>")

    if harmonics is not None and harmonics.harmonics:
        fundamental = html.escape(
            format_engineering(harmonics.fundamental_hz, "Hz")
        )
        parts += [
            "<h2>Harmonic rejection</h2>",
            (
                f"<p>Fundamental: {fundamental} "
                f"({harmonics.fundamental_s21_db:.3f} dB)</p>"
            ),
            "<table>",
            "<tr><th>Order</th><th>Frequency</th><th>S21</th><th>Suppression</th></tr>",
        ]
        for order, freq, s21, suppression in _harmonic_rows(harmonics):
            parts.append(
                f"<tr><td>{html.escape(order)}</td><td>{html.escape(freq)}</td>"
                f"<td>{html.escape(s21)}</td><td>{html.escape(suppression)}</td></tr>"
            )
        parts.append("</table>")
        parts.append(
            f"<p>Worst harmonic: order {harmonics.worst_order} "
            f"({harmonics.min_suppression_db:.1f} dB).</p>"
        )

    parts += ["<h2>Bill of materials</h2>", "<table>", "<tr>"]
    parts += [f"<th>{head}</th>" for head in _SHEET_HEADERS]
    parts += ["</tr>"]
    for row in rows:
        parts.append("<tr>")
        parts += [f"<td>{html.escape(cell)}</td>" for cell in _table_cells(row)]
        parts.append("</tr>")
    parts.append("</table>")

    if assumptions:
        parts.append("<h2>Assumptions</h2>")
        parts.append("<ul>")
        parts += [f"<li>{html.escape(item)}</li>" for item in assumptions]
        parts.append("</ul>")

    if notes:
        parts.append("<h2>Notes</h2>")
        parts.append("<ul>")
        parts += [f"<li>{html.escape(note)}</li>" for note in notes]
        parts.append("</ul>")

    parts += ["</body>", "</html>", ""]
    return "\n".join(parts)


MULTIPLEXER_BOM_COLUMNS: tuple[str, ...] = (
    "branch",
    *BOM_COLUMNS,
    "manufacturer",
    "mpn",
    "package",
)


def multiplexer_build_rows(
    branches: Sequence[tuple[str, Circuit]],
    *,
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> list[tuple[str, BuildSheetRow]]:
    """Expand each labelled branch into combined BOM rows."""
    tol = tolerances or {}
    part_map = parts or {}
    rows: list[tuple[str, BuildSheetRow]] = []
    for label, circuit in branches:
        branch_parts = {
            key.split(":", 1)[1]: value
            for key, value in part_map.items()
            if key.startswith(f"{label}:")
        }
        for row in build_sheet_rows(
            circuit,
            tolerances=tol.get(label, {}),
            series=series,
            group=group,
            parts=branch_parts,
        ):
            rows.append((label, row))
    return rows


def _multiplexer_assumptions(
    branches: Sequence[tuple[str, Circuit]],
) -> list[str]:
    items: list[str] = []
    for _label, circuit in branches:
        for item in assumptions_for_circuit(circuit):
            if item not in items:
                items.append(item)
    return items


def render_multiplexer_bom_csv(
    branches: Sequence[tuple[str, Circuit]],
    *,
    columns: Sequence[str] | None = None,
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> str:
    """Render a combined BOM with a leading ``branch`` column."""
    selected = tuple(columns) if columns is not None else MULTIPLEXER_BOM_COLUMNS
    if selected and selected[0] == "branch":
        selected = selected[1:]
    rows = multiplexer_build_rows(
        branches,
        tolerances=tolerances,
        series=series,
        group=group,
        parts=parts,
    )
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(("branch", *selected))
    for label, row in rows:
        writer.writerow([label, *[_column_value(row, column) for column in selected]])
    return buf.getvalue()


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


def render_multiplexer_build_sheet_markdown(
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
    """Render a combined Markdown system build sheet."""
    lines: list[str] = [f"# {title.strip() or 'Multiplexer build sheet'}"]
    if summary:
        lines += ["", "## System", "", "| Item | Value |", "| --- | --- |"]
        lines += [f"| {key} | {value} |" for key, value in summary]
    rows = multiplexer_build_rows(
        branches,
        tolerances=tolerances,
        series=series,
        group=group,
        parts=parts,
    )
    headers = ("Branch", *_SHEET_HEADERS)
    lines += [
        "",
        "## Bill of materials",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines += [
        "| " + " | ".join((label, *_table_cells(row))) + " |"
        for label, row in rows
    ]
    if assumptions:
        lines += ["", "## Assumptions", ""]
        lines += [f"- {item}" for item in assumptions]
    if notes:
        lines += ["", "## Notes", ""]
        lines += [f"- {note}" for note in notes]
    lines.append("")
    return "\n".join(lines)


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
    heading = html.escape(title.strip() or "Multiplexer build sheet")
    html_parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{heading}</title>",
        "<style>",
        "body{font-family:sans-serif;margin:2rem;color:#111}",
        "table{border-collapse:collapse;margin-top:.5rem}",
        "th,td{border:1px solid #999;padding:.3rem .5rem;text-align:left}",
        "th{background:#eee}",
        "h1{margin-bottom:.2rem}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{heading}</h1>",
    ]
    if summary:
        html_parts += ["<h2>System</h2>", "<table>"]
        html_parts += [
            f"<tr><th>{html.escape(key)}</th><td>{html.escape(value)}</td></tr>"
            for key, value in summary
        ]
        html_parts.append("</table>")
    rows = multiplexer_build_rows(
        branches,
        tolerances=tolerances,
        series=series,
        group=group,
        parts=parts,
    )
    headers = ("Branch", *_SHEET_HEADERS)
    html_parts += ["<h2>Bill of materials</h2>", "<table>", "<tr>"]
    html_parts += [f"<th>{html.escape(head)}</th>" for head in headers]
    html_parts += ["</tr>"]
    for label, row in rows:
        html_parts.append("<tr>")
        html_parts += [
            f"<td>{html.escape(cell)}</td>"
            for cell in (label, *_table_cells(row))
        ]
        html_parts.append("</tr>")
    html_parts.append("</table>")
    if assumptions:
        html_parts.append("<h2>Assumptions</h2>")
        html_parts.append("<ul>")
        html_parts += [f"<li>{html.escape(item)}</li>" for item in assumptions]
        html_parts.append("</ul>")
    if notes:
        html_parts.append("<h2>Notes</h2>")
        html_parts.append("<ul>")
        html_parts += [f"<li>{html.escape(note)}</li>" for note in notes]
        html_parts.append("</ul>")
    html_parts += ["</body>", "</html>", ""]
    return "\n".join(html_parts)


def write_multiplexer_build_sheet(
    branches: Sequence[tuple[str, Circuit]],
    path: Path | str,
    *,
    summary: Sequence[tuple[str, str]] = (),
    title: str = "",
    notes: Sequence[str] = (),
    assumptions: Sequence[str] | None = None,
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    columns: Sequence[str] | None = None,
    parts: Mapping[str, LibraryPart] | None = None,
) -> Path:
    """Write a combined system BOM/build sheet (CSV, Markdown or HTML)."""
    target = Path(path)
    assumption_items = (
        _multiplexer_assumptions(branches)
        if assumptions is None
        else list(assumptions)
    )
    suffix = target.suffix.lower()
    if suffix == ".csv":
        text = render_multiplexer_bom_csv(
            branches,
            columns=columns,
            tolerances=tolerances,
            series=series,
            group=group,
            parts=parts,
        )
    elif suffix in {".md", ".markdown"}:
        text = render_multiplexer_build_sheet_markdown(
            branches,
            summary=summary,
            title=title,
            notes=notes,
            assumptions=assumption_items,
            tolerances=tolerances,
            series=series,
            group=group,
            parts=parts,
        )
    elif suffix in {".html", ".htm"}:
        text = render_multiplexer_build_sheet_html(
            branches,
            summary=summary,
            title=title,
            notes=notes,
            assumptions=assumption_items,
            tolerances=tolerances,
            series=series,
            group=group,
            parts=parts,
        )
    else:
        raise BuildSheetError(
            f"unsupported build-sheet extension {suffix!r} (use .csv, .md or .html)"
        )
    target.write_text(text, encoding="utf-8")
    return target


def write_build_sheet(
    circuit: Circuit,
    path: Path | str,
    *,
    spec: FilterSpec | None = None,
    tolerances: Mapping[str, float] | None = None,
    stress: StressReport | None = None,
    power_w: float = 0.0,
    harmonics: HarmonicReport | None = None,
    title: str = "",
    notes: Sequence[str] = (),
    series: ESeries | None = None,
    group: bool = False,
    columns: Sequence[str] | None = None,
    assumptions: Sequence[str] | None = None,
) -> Path:
    """Write a build sheet, choosing the format from the file extension.

    ``.csv`` writes the BOM table only; ``.md``/``.markdown`` and
    ``.html``/``.htm`` include the specification summary and notes. ``series``
    snaps L/C to an E-series; ``group`` merges identical parts by quantity.
    """
    target = Path(path)
    rows = build_sheet_rows(
        circuit,
        tolerances=tolerances,
        stress=stress,
        series=series,
        group=group,
    )
    assumption_items = (
        assumptions_for_circuit(circuit) if assumptions is None else tuple(assumptions)
    )
    note_items = list(notes)
    if stress is not None and stress.is_sweep and stress.sweep_start_hz is not None:
        note_items.append(
            "Peak V/I are worst-case over "
            f"{format_engineering(stress.sweep_start_hz, 'Hz')}–"
            f"{format_engineering(stress.sweep_stop_hz or 0.0, 'Hz')} "
            f"({stress.points} points); the two maxima may occur at different "
            "frequencies."
        )
    practicality = assess_practicality(circuit)
    if practicality is not None:
        note_items.append(f"Practicality: {practicality.summary}")
        note_items.extend(
            f"Practicality warning: {warning}"
            for warning in practicality.warnings
        )
        note_items.extend(
            f"Practicality suggestion: {suggestion}"
            for suggestion in practicality.suggestions
        )
    guide_note = build_guide_note(spec)
    if guide_note is not None:
        note_items.append(guide_note)
    suffix = target.suffix.lower()
    if suffix == ".csv":
        text = render_bom_csv(rows, columns=columns)
    elif suffix in {".md", ".markdown"}:
        text = render_build_sheet_markdown(
            rows,
            spec=spec,
            power_w=power_w,
            harmonics=harmonics,
            title=title,
            notes=note_items,
            assumptions=assumption_items,
        )
    elif suffix in {".html", ".htm"}:
        text = render_build_sheet_html(
            rows,
            spec=spec,
            power_w=power_w,
            harmonics=harmonics,
            title=title,
            notes=note_items,
            assumptions=assumption_items,
        )
    else:
        raise BuildSheetError(
            f"unsupported build-sheet extension {suffix!r} (use .csv, .md or .html)"
        )
    target.write_text(text, encoding="utf-8")
    return target


__all__ = [
    "BOM_COLUMNS",
    "MULTIPLEXER_BOM_COLUMNS",
    "BuildSheetError",
    "BuildSheetRow",
    "build_sheet_rows",
    "multiplexer_build_rows",
    "render_bom_csv",
    "render_build_sheet_html",
    "render_build_sheet_markdown",
    "render_multiplexer_bom_csv",
    "render_multiplexer_bom_table_html",
    "render_multiplexer_build_sheet_html",
    "render_multiplexer_build_sheet_markdown",
    "summary_pairs",
    "write_build_sheet",
    "write_multiplexer_build_sheet",
]
