"""CSV renderers for filter and multiplexer BOMs."""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping, Sequence

from filterdesk.components_std import ESeries, LibraryPart
from filterdesk.domain.circuit import (
    Circuit,
)
from filterdesk.io.build_sheet.models import (
    BOM_COLUMNS,
    MULTIPLEXER_BOM_COLUMNS,
    BuildSheetRow,
)
from filterdesk.io.build_sheet.rows import _column_value, multiplexer_build_rows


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


__all__ = [
    "render_bom_csv",
    "render_multiplexer_bom_csv",
]
