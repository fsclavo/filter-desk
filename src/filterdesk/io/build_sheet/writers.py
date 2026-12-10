"""Build-sheet writers that choose CSV, Markdown or HTML output."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from filterdesk.analysis.harmonics import HarmonicReport
from filterdesk.analysis.practicality import assess_practicality
from filterdesk.analysis.stress import StressReport
from filterdesk.components_std import ESeries, LibraryPart
from filterdesk.confidence import assumptions_for_circuit
from filterdesk.domain.circuit import (
    Circuit,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering
from filterdesk.io.build_sheet.csv import render_bom_csv, render_multiplexer_bom_csv
from filterdesk.io.build_sheet.html import (
    render_build_sheet_html,
    render_multiplexer_build_sheet_html,
)
from filterdesk.io.build_sheet.markdown import (
    render_build_sheet_markdown,
    render_multiplexer_build_sheet_markdown,
)
from filterdesk.io.build_sheet.models import BuildSheetError
from filterdesk.io.build_sheet.rows import _multiplexer_assumptions, build_sheet_rows
from filterdesk.services.build_guides import build_guide_note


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
            f"Practicality warning: {warning}" for warning in practicality.warnings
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
        _multiplexer_assumptions(branches) if assumptions is None else list(assumptions)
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


__all__ = [
    "write_build_sheet",
    "write_multiplexer_build_sheet",
]
