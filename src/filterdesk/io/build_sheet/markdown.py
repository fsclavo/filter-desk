"""Markdown renderers for filter and multiplexer build sheets."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from filterdesk.analysis.harmonics import HarmonicReport
from filterdesk.components_std import ESeries, LibraryPart
from filterdesk.domain.circuit import (
    Circuit,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering
from filterdesk.io.build_sheet.models import _SHEET_HEADERS, BuildSheetRow
from filterdesk.io.build_sheet.rows import (
    _table_cells,
    multiplexer_build_rows,
    summary_pairs,
)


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
        "| " + " | ".join((label, *_table_cells(row))) + " |" for label, row in rows
    ]
    if assumptions:
        lines += ["", "## Assumptions", ""]
        lines += [f"- {item}" for item in assumptions]
    if notes:
        lines += ["", "## Notes", ""]
        lines += [f"- {note}" for note in notes]
    lines.append("")
    return "\n".join(lines)


__all__ = [
    "render_build_sheet_markdown",
    "render_multiplexer_build_sheet_markdown",
]
